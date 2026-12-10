from __future__ import annotations

import logging
from types import MappingProxyType
from typing import Any

import django
import pytest
from django.core.exceptions import ImproperlyConfigured
from django.template import Context
from django.test import RequestFactory, override_settings
from django.urls import ResolverMatch

from djslots import (
    Action,
    CallableContribution,
    MenuGroup,
    MenuItem,
    SlotContext,
    SlotSpec,
    TemplateContribution,
    conf,
)
from djslots.checks import check_djslots
from djslots.menus import build_slot_menu
from djslots.render import render_slot_debug, render_slot_prod
from djslots.signals import contribution_failed
from djslots.templatetags.djslots import rebind_slot_tag
from djslots.testing import build_snapshot, override_snapshot, render_slot
from djslots.visibility import explain_visibility, is_visible


class _PermCacheUser:
    is_authenticated = True
    is_active = True
    is_superuser = False

    def __init__(self, perms: set[str] | frozenset[str]) -> None:
        self._perm_cache = perms
        self.has_perm_calls = 0

    def has_perm(self, perm: str) -> bool:
        self.has_perm_calls += 1
        return perm in self._perm_cache


class _WrappedLazyUser:
    is_authenticated = True
    is_active = True
    is_superuser = False

    def __init__(self, perms: set[str]) -> None:
        self._wrapped = _PermCacheUser(perms)


class _SuperUser:
    is_authenticated = True
    is_superuser = True

    def __init__(self, *, active: bool = True) -> None:
        self.is_active = active
        self.has_perm_calls = 0

    def has_perm(self, perm: str) -> bool:
        self.has_perm_calls += 1
        return False


def custom_perm_checker(user: Any, perm: str, ctx: SlotContext) -> bool:
    if getattr(user, "is_owner", False):
        return True
    return perm in getattr(user, "_perm_cache", set())


def custom_feature_checker(feature: str, ctx: SlotContext) -> bool:
    return feature == "billing"


# ---------------------------------------------------------------------------
# 1. Permission Management: Best, Worst, and Edge Cases
# ---------------------------------------------------------------------------


def test_perm_cache_fast_path_set_and_frozenset() -> None:
    contrib = TemplateContribution(
        id="testapp.perm_fast",
        slot="tests.enh.slot",
        template="tests/contrib.html",
        permissions=("testapp.view_a", "testapp.view_b"),
    )
    perms = {"testapp.view_a", "testapp.view_b"}
    for perm_container in (perms, frozenset(perms)):
        user = _PermCacheUser(perm_container)
        req = RequestFactory().get("/")
        req.user = user  # type: ignore[assignment]
        ctx = SlotContext(request=req, kwargs={}, template_context=Context({}))

        assert is_visible(contrib, ctx) is True
        assert explain_visibility(contrib, ctx) == (True, ())
        assert user.has_perm_calls == 0


def test_perm_cache_wrapped_lazy_user_and_partial_and_failure() -> None:
    contrib = TemplateContribution(
        id="testapp.perm_and",
        slot="tests.enh.slot",
        template="tests/contrib.html",
        permissions=("testapp.view_a", "testapp.view_b", "testapp.view_c"),
    )
    req = RequestFactory().get("/")
    req.user = _WrappedLazyUser({"testapp.view_a", "testapp.view_b"})  # type: ignore[assignment]
    ctx = SlotContext(request=req, kwargs={}, template_context=Context({}))

    assert is_visible(contrib, ctx) is False
    # Exact missing 3rd permission reported
    assert explain_visibility(contrib, ctx) == (False, ("PERMISSION_DENIED:testapp.view_c",))


def test_superuser_active_vs_inactive_edge_case() -> None:
    contrib = TemplateContribution(
        id="testapp.su",
        slot="tests.enh.slot",
        template="tests/contrib.html",
        permissions=("billing.admin",),
    )
    active_su = _SuperUser(active=True)
    req1 = RequestFactory().get("/")
    req1.user = active_su  # type: ignore[assignment]
    ctx1 = SlotContext(request=req1, kwargs={}, template_context=Context({}))
    assert is_visible(contrib, ctx1) is True
    assert explain_visibility(contrib, ctx1) == (True, ())
    assert active_su.has_perm_calls == 0

    # Worst case: inactive superuser must NOT bypass permission checks
    inactive_su = _SuperUser(active=False)
    req2 = RequestFactory().get("/")
    req2.user = inactive_su  # type: ignore[assignment]
    ctx2 = SlotContext(request=req2, kwargs={}, template_context=Context({}))
    assert is_visible(contrib, ctx2) is False
    assert explain_visibility(contrib, ctx2) == (False, ("PERMISSION_DENIED:billing.admin",))


def test_unauthenticated_user_with_perm_cache_still_denied() -> None:
    contrib = TemplateContribution(
        id="testapp.unauth",
        slot="tests.enh.slot",
        template="tests/contrib.html",
        permissions=("testapp.view_a",),
    )

    class UnauthWithCache:
        is_authenticated = False
        is_anonymous = True
        _perm_cache = frozenset({"testapp.view_a"})

    req = RequestFactory().get("/")
    req.user = UnauthWithCache()  # type: ignore[assignment]
    ctx = SlotContext(request=req, kwargs={}, template_context=Context({}))
    assert is_visible(contrib, ctx) is False
    assert explain_visibility(contrib, ctx) == (False, ("PERMISSION_DENIED:testapp.view_a",))


def test_custom_permission_checker_dotted_path_without_context_unsafe_memoization() -> None:
    calls: list[str] = []

    def counting_checker(user: Any, perm: str, ctx: SlotContext) -> bool:
        calls.append(perm)
        return custom_perm_checker(user, perm, ctx)

    contrib = TemplateContribution(
        id="testapp.owner_bypass",
        slot="tests.enh.slot",
        template="tests/contrib.html",
        permissions=("billing.manage",),
    )

    class OwnerUser:
        is_authenticated = True
        is_owner = True

    with override_settings(DJSLOTS={"PERMISSION_CHECKER": counting_checker}):
        conf.reload_conf()
        req = RequestFactory().get("/")
        req.user = OwnerUser()  # type: ignore[assignment]
        ctx = SlotContext(request=req, kwargs={}, template_context=Context({}))
        assert is_visible(contrib, ctx) is True
        assert explain_visibility(contrib, ctx) == (True, ())
        # Custom checkers receive context and may depend on it, so each check runs.
        assert calls == ["billing.manage", "billing.manage"]

    # Also verify dotted-path resolution works
    with override_settings(
        DJSLOTS={"PERMISSION_CHECKER": "tests.test_enhancements.custom_perm_checker"}
    ):
        conf.reload_conf()
        req2 = RequestFactory().get("/")
        req2.user = OwnerUser()  # type: ignore[assignment]
        ctx2 = SlotContext(request=req2, kwargs={}, template_context=Context({}))
        assert is_visible(contrib, ctx2) is True

    # Missing user still returns False / NO_USER even with custom checker
    with override_settings(DJSLOTS={"PERMISSION_CHECKER": counting_checker}):
        conf.reload_conf()
        req3 = RequestFactory().get("/")
        ctx3 = SlotContext(request=req3, kwargs={}, template_context=Context({}))
        assert is_visible(contrib, ctx3) is False
        assert explain_visibility(contrib, ctx3) == (False, ("NO_USER",))

    conf.reload_conf()


def test_invalid_hooks_raise_on_reload_conf() -> None:
    with (
        override_settings(DJSLOTS={"FEATURE_CHECKER": 12345}),
        pytest.raises(ImproperlyConfigured, match="FEATURE_CHECKER"),
    ):
        conf.reload_conf()

    with (
        override_settings(DJSLOTS={"PERMISSION_CHECKER": "not.a.real.module.fn"}),
        pytest.raises(ImportError),
    ):
        conf.reload_conf()

    conf.reload_conf()


# ---------------------------------------------------------------------------
# 2. Feature / Module Gating: Best, Worst, and Short-Circuit Edge Cases
# ---------------------------------------------------------------------------


def test_feature_checker_dotted_path_and_all_kinds() -> None:
    with override_settings(
        DJSLOTS={"FEATURE_CHECKER": "tests.test_enhancements.custom_feature_checker"}
    ):
        conf.reload_conf()
        snap = build_snapshot(
            slots=[SlotSpec(name="tests.enh.nav", description="Nav")],
            contributions=[
                MenuGroup(
                    id="testapp.grp_off",
                    slot="tests.enh.nav",
                    label="Tickets",
                    slug="tickets",
                    feature="tickets",
                ),
                MenuItem(
                    id="testapp.item_on",
                    slot="tests.enh.nav",
                    label="Billing",
                    url_name="home",
                    feature="billing",
                ),
                Action(
                    id="testapp.act_off",
                    slot="tests.enh.nav",
                    label="Ticket Action",
                    href="/tickets/",
                    feature="tickets",
                ),
                CallableContribution(
                    id="testapp.call_off",
                    slot="tests.enh.nav",
                    render=lambda _ctx: "x",  # type: ignore[arg-type, return-value]
                    feature="tickets",
                ),
            ],
        )
        with override_snapshot(snap):
            req = RequestFactory().get("/")
            ctx = SlotContext(request=req, kwargs={}, template_context=Context({}))
            menu = build_slot_menu("tests.enh.nav", ctx)
            assert [m.id for m in menu] == ["testapp.item_on"]

    conf.reload_conf()


def test_feature_short_circuits_before_permissions_and_after_models() -> None:
    feature_calls: list[str] = []
    perm_calls: list[str] = []
    visible_calls = 0

    def feat_checker(feature: str, ctx: SlotContext) -> Any:
        feature_calls.append(feature)
        return 0  # truthy/falsy coercion test -> False

    def perm_checker(user: Any, perm: str, ctx: SlotContext) -> bool:
        perm_calls.append(perm)
        return True

    def pred(_ctx: SlotContext) -> bool:
        nonlocal visible_calls
        visible_calls += 1
        return True

    contrib = TemplateContribution(
        id="testapp.short_circuit",
        slot="tests.enh.slot",
        template="tests/contrib.html",
        models=("testapp.widget",),
        feature="disabled_mod",
        permissions=("testapp.view_widget",),
        visible=pred,
    )

    with override_settings(
        DJSLOTS={"FEATURE_CHECKER": feat_checker, "PERMISSION_CHECKER": perm_checker}
    ):
        conf.reload_conf()
        # 1. Model mismatch short-circuits before feature_checker
        req = RequestFactory().get("/")
        ctx_no_model = SlotContext(request=req, kwargs={}, template_context=Context({}))
        assert is_visible(contrib, ctx_no_model) is False
        assert feature_calls == []

        # 2. Model matches -> feature_checker returns False -> short-circuits before perm & visible
        class FakeWidget:
            class _meta:
                label_lower = "testapp.widget"

        ctx_with_model = SlotContext(
            request=req, kwargs={"object": FakeWidget()}, template_context=Context({})
        )
        assert is_visible(contrib, ctx_with_model) is False
        assert explain_visibility(contrib, ctx_with_model) == (
            False,
            ("FEATURE_DISABLED:disabled_mod",),
        )
        assert feature_calls == ["disabled_mod", "disabled_mod"]
        assert perm_calls == []
        assert visible_calls == 0

    conf.reload_conf()


def test_feature_without_checker_emits_w070_and_defaults_enabled() -> None:
    snap = build_snapshot(
        slots=[SlotSpec(name="tests.enh.slot", description="Enhancement slot")],
        contributions=[
            TemplateContribution(
                id="testapp.f_warn",
                slot="tests.enh.slot",
                template="tests/contrib.html",
                feature="billing",
            )
        ],
    )
    with override_settings(DJSLOTS={"FEATURE_CHECKER": None}):
        conf.reload_conf()
        with override_snapshot(snap):
            msgs = check_djslots()
            assert "djslots.W070" in {m.id for m in msgs}
            req = RequestFactory().get("/")
            ctx = SlotContext(request=req, kwargs={}, template_context=Context({}))
            assert is_visible(snap.by_id["testapp.f_warn"], ctx) is True
    conf.reload_conf()


# ---------------------------------------------------------------------------
# 3. Django 6.0 Partialdef Addressing: Best, Missing Partial, & Pre-6.0 Edge
# ---------------------------------------------------------------------------


def test_django_6_partialdef_best_and_missing_partial_cases() -> None:
    good = TemplateContribution(
        id="testapp.partial_card",
        slot="tests.enh.partial",
        template="tests/partials_fixture.html#card_snippet",
    )
    missing_partial = TemplateContribution(
        id="testapp.partial_missing",
        slot="tests.enh.partial",
        template="tests/partials_fixture.html#nonexistent_partial",
    )
    snap = build_snapshot(
        slots=[SlotSpec(name="tests.enh.partial", description="Partial slot")],
        contributions=[good, missing_partial],
    )
    failed_events: list[str] = []

    def on_fail(sender: Any, contribution: Any, **kwargs: Any) -> None:
        failed_events.append(contribution.id)

    contribution_failed.connect(on_fail)
    try:
        with override_settings(DEBUG=False, DJSLOTS={"DEBUG_OVERLAY": False, "STRICT": False}):
            conf.reload_conf()
            rebind_slot_tag()
            with override_snapshot(snap):
                msgs = check_djslots()
                e003_objs = [m.obj.id for m in msgs if m.id == "djslots.E003"]
                assert "testapp.partial_card" not in e003_objs
                assert "testapp.partial_missing" in e003_objs

                # In prod (STRICT=False), good partial renders and missing partial degrades silently
                html = render_slot("tests.enh.partial", title="Hello Partial")
                assert '<div class="partial-card">Hello Partial</div>' in html
                assert failed_events == ["testapp.partial_missing"]
    finally:
        contribution_failed.disconnect(on_fail)

    conf.reload_conf()
    rebind_slot_tag()


def test_pre_django_6_check_emits_e009(monkeypatch: pytest.MonkeyPatch) -> None:
    contrib = TemplateContribution(
        id="testapp.partial_legacy",
        slot="tests.enh.partial",
        template="tests/partials_fixture.html#card_snippet",
    )
    snap = build_snapshot(
        slots=[SlotSpec(name="tests.enh.partial", description="Partial slot")],
        contributions=[contrib],
    )
    monkeypatch.setattr(django, "VERSION", (5, 2, 0, "final", 0))
    with override_snapshot(snap):
        msgs = check_djslots()
        assert "djslots.E009" in {m.id for m in msgs}


# ---------------------------------------------------------------------------
# 4. Active-Route Specificity for MenuItem
# ---------------------------------------------------------------------------


def test_menu_item_active_url_names_prefixes_and_negative_cases() -> None:
    snap = build_snapshot(
        slots=[SlotSpec(name="tests.enh.nav", description="Nav")],
        contributions=[
            MenuItem(
                id="testapp.invoices",
                slot="tests.enh.nav",
                label="Invoices",
                url_name="home",
                active_url_names=("invoice-detail", "invoice-edit"),
                active_prefixes=("/crm/invoices/",),
            )
        ],
    )
    with override_snapshot(snap):
        # Prefix match even when resolver_match is None
        req_prefix = RequestFactory().get("/crm/invoices/42/edit/")
        items = build_slot_menu(
            "tests.enh.nav",
            SlotContext(request=req_prefix, kwargs={}, template_context=Context({})),
        )
        assert items[0].active is True

        # Non-matching near-prefix (/crm/invoice/ != /crm/invoices/)
        req_miss = RequestFactory().get("/crm/invoice/42/")
        items_miss = build_slot_menu(
            "tests.enh.nav",
            SlotContext(request=req_miss, kwargs={}, template_context=Context({})),
        )
        assert items_miss[0].active is False

        # view_name match in active_url_names
        req_view = RequestFactory().get("/other/")
        req_view.resolver_match = ResolverMatch(
            func=lambda r: None,
            args=(),
            kwargs={},
            url_name="other",
            app_names=["billing"],
            namespaces=["billing"],
        )
        # view_name becomes "billing:other"
        req_route = RequestFactory().get("/other/")
        req_route.resolver_match = ResolverMatch(
            func=lambda r: None,
            args=(),
            kwargs={},
            url_name="invoice-edit",
        )
        items_route = build_slot_menu(
            "tests.enh.nav",
            SlotContext(request=req_route, kwargs={}, template_context=Context({})),
        )
        assert items_route[0].active is True


# ---------------------------------------------------------------------------
# 5. SlotSpec.meta, Context Type Validation, & HTMX Overlay Script Injection
# ---------------------------------------------------------------------------


def test_slot_spec_meta_immutable_and_context_validation_edge_cases(
    caplog: pytest.LogCaptureFixture,
) -> None:
    spec = SlotSpec(
        name="tests.enh.typed",
        description="Typed slot",
        context={"count": int},
        meta={"accepts": "card"},
    )
    assert isinstance(spec.meta, MappingProxyType)
    with pytest.raises(TypeError):
        spec.meta["accepts"] = "button"  # type: ignore[index]

    snap = build_snapshot(slots=[spec], contributions=[])
    req = RequestFactory().get("/")

    with override_settings(DEBUG=True, DJSLOTS={"DEBUG_OVERLAY": True}):
        conf.reload_conf()
        with override_snapshot(snap), caplog.at_level(logging.WARNING, logger="djslots"):
            # Valid type -> no warning
            render_slot_debug(Context({"request": req}), "tests.enh.typed", count=5)
            assert caplog.text == ""

            # None value -> allowed without warning
            render_slot_debug(Context({"request": req}), "tests.enh.typed", count=None)
            assert caplog.text == ""

            # Wrong type -> logs warning
            render_slot_debug(Context({"request": req}), "tests.enh.typed", count="bad")
            assert "expected int, got str" in caplog.text

    # Prod renderer skips context validation overhead
    caplog.clear()
    with override_settings(DEBUG=False, DJSLOTS={"DEBUG_OVERLAY": False}):
        conf.reload_conf()
        with override_snapshot(snap), caplog.at_level(logging.WARNING, logger="djslots"):
            render_slot_prod(Context({"request": req}), "tests.enh.typed", count="bad")
            assert caplog.text == ""

    conf.reload_conf()


def test_htmx_and_csp_nonce_overlay_script_injection() -> None:
    snap = build_snapshot(
        slots=[SlotSpec(name="tests.enh.htmx", description="HTMX slot")],
        contributions=[],
    )
    with override_settings(DEBUG=True, DJSLOTS={"DEBUG_OVERLAY": True}):
        conf.reload_conf()
        with override_snapshot(snap):
            # Normal request with ?slots=1 + csp_nonce injects script once
            req_normal = RequestFactory().get("/?slots=1")
            req_normal.csp_nonce = "nonce-xyz"  # type: ignore[attr-defined]
            html1 = render_slot_debug(Context({"request": req_normal}), "tests.enh.htmx")
            html2 = render_slot_debug(Context({"request": req_normal}), "tests.enh.htmx")
            assert 'nonce="nonce-xyz"' in html1
            assert "overlay.js" in html1
            assert "overlay.js" not in html2

            # HTMX header skips script injection
            req_hx_hdr = RequestFactory().get("/?slots=1", HTTP_HX_REQUEST="true")
            html_hx = render_slot_debug(Context({"request": req_hx_hdr}), "tests.enh.htmx")
            assert "overlay.js" not in html_hx
            assert "<!--djslots:start" in html_hx

            # django-htmx request.htmx attribute skips script injection
            req_hx_attr = RequestFactory().get("/?slots=1")
            req_hx_attr.htmx = True  # type: ignore[attr-defined]
            html_hx2 = render_slot_debug(Context({"request": req_hx_attr}), "tests.enh.htmx")
            assert "overlay.js" not in html_hx2

            # ?slots=0 without cookie skips script injection
            req_off = RequestFactory().get("/?slots=0")
            html_off = render_slot_debug(Context({"request": req_off}), "tests.enh.htmx")
            assert "overlay.js" not in html_off

    conf.reload_conf()


def test_slot_placeholder_callable_and_template_and_prod_modes() -> None:
    from django.template import Template
    from django.utils.safestring import SafeString, mark_safe

    def make_placeholder(ctx) -> SafeString:
        return mark_safe('<span class="ghost-badge">Ghost</span>')

    spec = SlotSpec(
        name="tests.enh.ph",
        description="Placeholder test",
        placeholder=make_placeholder,
    )
    snap = build_snapshot(slots=[spec], contributions=[])

    with override_settings(DEBUG=True, DJSLOTS={"DEBUG_OVERLAY": True}):
        conf.reload_conf()
        with override_snapshot(snap):
            # Overlay OFF -> no placeholder rendered, empty=1
            req_off = RequestFactory().get("/")
            html_off = render_slot_debug(Context({"request": req_off}), "tests.enh.ph")
            assert "ghost-badge" not in html_off
            assert 'empty=1 ids=""' in html_off

            # Overlay ON via ?slots=1 -> placeholder rendered, empty=1
            req_on = RequestFactory().get("/?slots=1")
            html_on = render_slot_debug(Context({"request": req_on}), "tests.enh.ph")
            assert '<span class="ghost-badge">Ghost</span>' in html_on
            assert 'empty=1 ids=""' in html_on

            # Overlay ON via cookie -> placeholder rendered
            req_cookie = RequestFactory().get("/")
            req_cookie.COOKIES["djslots_overlay"] = "1"
            html_cookie = render_slot_debug(Context({"request": req_cookie}), "tests.enh.ph")
            assert '<span class="ghost-badge">Ghost</span>' in html_cookie

            # ?slots=0 overrides cookie -> placeholder NOT rendered
            req_disable = RequestFactory().get("/?slots=0")
            req_disable.COOKIES["djslots_overlay"] = "1"
            html_disable = render_slot_debug(Context({"request": req_disable}), "tests.enh.ph")
            assert "ghost-badge" not in html_disable

    # With a visible contribution -> placeholder NOT rendered, empty=0 and ids populated
    snap_with_contrib = build_snapshot(
        slots=[spec],
        contributions=[
            CallableContribution(
                id="tests.enh.c1",
                slot="tests.enh.ph",
                render=lambda ctx: mark_safe('<span class="real-badge">Real</span>'),
            )
        ],
    )
    with override_settings(DEBUG=True, DJSLOTS={"DEBUG_OVERLAY": True}):
        conf.reload_conf()
        with override_snapshot(snap_with_contrib):
            req_on = RequestFactory().get("/?slots=1")
            html_full = render_slot_debug(Context({"request": req_on}), "tests.enh.ph")
            assert "real-badge" in html_full
            assert "ghost-badge" not in html_full
            assert 'empty=0 ids="tests.enh.c1"' in html_full

    # Prod mode: placeholder_in_prod=False omits placeholder; placeholder_in_prod=True renders it
    with override_settings(DEBUG=False, DJSLOTS={"DEBUG_OVERLAY": False}):
        conf.reload_conf()
        with override_snapshot(snap):
            req_on = RequestFactory().get("/?slots=1")
            assert render_slot_prod(Context({"request": req_on}), "tests.enh.ph") == ""

    spec_prod = SlotSpec(
        name="tests.enh.ph_prod",
        description="Prod placeholder",
        placeholder=make_placeholder,
        placeholder_in_prod=True,
    )
    snap_prod = build_snapshot(slots=[spec_prod], contributions=[])
    with override_settings(DEBUG=False, DJSLOTS={"DEBUG_OVERLAY": False}):
        conf.reload_conf()
        with override_snapshot(snap_prod):
            req = RequestFactory().get("/")
            assert '<span class="ghost-badge">Ghost</span>' in render_slot_prod(
                Context({"request": req}), "tests.enh.ph_prod"
            )

    # Template tag {% slot "name" placeholder="..." %} override + Django 6.0 partial
    spec_tag = SlotSpec(name="tests.enh.ph_tag", description="Tag override")
    snap_tag = build_snapshot(slots=[spec_tag], contributions=[])
    with override_settings(DEBUG=True, DJSLOTS={"DEBUG_OVERLAY": True}):
        conf.reload_conf()
        rebind_slot_tag()
        tpl = Template(
            '{% load djslots %}{% slot "tests.enh.ph_tag" '
            'placeholder="tests/partials_fixture.html#card_snippet" title="Ghost Card" %}'
        )
        with override_snapshot(snap_tag):
            req_on = RequestFactory().get("/?slots=1")
            rendered = tpl.render(Context({"request": req_on}))
            assert '<div class="partial-card">Ghost Card</div>' in rendered
            assert 'empty=1 ids=""' in rendered

    conf.reload_conf()
    rebind_slot_tag()


def test_slot_placeholder_safestring_enforcement_and_checks(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from djslots import checks as djslots_checks
    from djslots import declarations as djslots_decl

    # Callable returning plain str -> TypeError in DEBUG=True, escaped in DEBUG=False
    bad_spec = SlotSpec(
        name="tests.enh.bad_ph",
        description="Unsafe placeholder",
        placeholder=lambda ctx: "<script>alert(1)</script>",  # type: ignore[arg-type,return-value]
    )
    snap_bad = build_snapshot(slots=[bad_spec], contributions=[])
    req_on = RequestFactory().get("/?slots=1")

    with override_settings(DEBUG=True, DJSLOTS={"DEBUG_OVERLAY": True}):
        conf.reload_conf()
        with override_snapshot(snap_bad), pytest.raises(TypeError, match="SafeString"):
            render_slot_debug(Context({"request": req_on}), "tests.enh.bad_ph")

    bad_prod = SlotSpec(
        name="tests.enh.bad_ph_prod",
        description="Unsafe prod placeholder",
        placeholder=lambda ctx: "<b>unsafe</b>",  # type: ignore[arg-type,return-value]
        placeholder_in_prod=True,
    )
    snap_bad_prod = build_snapshot(slots=[bad_prod], contributions=[])
    with override_settings(DEBUG=False, DJSLOTS={"DEBUG_OVERLAY": False}):
        conf.reload_conf()
        with override_snapshot(snap_bad_prod):
            out = render_slot_prod(Context({"request": req_on}), "tests.enh.bad_ph_prod")
            assert "&lt;b&gt;unsafe&lt;/b&gt;" in out

    # check_djslots emits E003 for missing placeholder template
    missing_tpl_spec = SlotSpec(
        name="tests.enh.missing_ph",
        description="Missing placeholder tpl",
        placeholder="does_not_exist/ghost.html",
    )
    snap_missing = build_snapshot(slots=[missing_tpl_spec], contributions=[])
    with override_snapshot(snap_missing):
        errs = [e for e in djslots_checks.check_djslots(None) if e.id == "djslots.E003"]
        assert any("does_not_exist/ghost.html" in e.msg for e in errs)

    # Pre-Django 6.0 rejects '#' in SlotSpec.placeholder at declaration and check time
    monkeypatch.setattr(djslots_decl.django, "VERSION", (5, 2, 0, "final", 0))
    with pytest.raises(ValueError, match=r"Django >= 6\.0"):
        SlotSpec(
            name="tests.enh.dj5_ph",
            description="DJ5 partial placeholder",
            placeholder="tests/partials.html#pill",
        )

    conf.reload_conf()
