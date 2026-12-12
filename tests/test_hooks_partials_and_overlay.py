from __future__ import annotations

import logging
from types import MappingProxyType
from typing import Any

import django
import pytest
from django.core.exceptions import ImproperlyConfigured
from django.template import Context
from django.test import RequestFactory, override_settings

from djslots import (
    Contribution,
    SlotContext,
    SlotSpec,
    conf,
)
from djslots.checks import check_djslots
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
    contrib = Contribution(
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
    contrib = Contribution(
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
    contrib = Contribution(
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
    contrib = Contribution(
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


def test_custom_permission_checker_dotted_path_and_memoization() -> None:
    calls: list[str] = []

    def counting_checker(user: Any, perm: str, ctx: SlotContext) -> bool:
        calls.append(perm)
        return custom_perm_checker(user, perm, ctx)

    contrib = Contribution(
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
        # Memoized across repeated calls in the same request
        assert calls == ["billing.manage"]

    # Also verify dotted-path resolution works
    with override_settings(
        DJSLOTS={"PERMISSION_CHECKER": "tests.test_hooks_partials_and_overlay.custom_perm_checker"}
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


def test_feature_checker_memoized_dotted_path() -> None:
    with override_settings(
        DJSLOTS={"FEATURE_CHECKER": "tests.test_hooks_partials_and_overlay.custom_feature_checker"}
    ):
        conf.reload_conf()
        snap = build_snapshot(
            slots=[
                SlotSpec(
                    name="tests.enh.nav",
                    description="Nav",
                    template="tests/contrib.html",
                )
            ],
            contributions=[
                Contribution(
                    id="testapp.grp_off",
                    slot="tests.enh.nav",
                    template="tests/contrib.html",
                    feature="tickets",
                ),
                Contribution(
                    id="testapp.item_on",
                    slot="tests.enh.nav",
                    template="tests/contrib.html",
                    context_fn=lambda _ctx: {"extra_var": "billing_on"},
                    feature="billing",
                ),
            ],
        )
        with override_snapshot(snap):
            out = render_slot("tests.enh.nav")
            assert "billing_on" in out
            assert out.count("contrib") == 1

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

    contrib = Contribution(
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

        # 2. Model matches without user -> permissions short-circuits before feature & visible
        class FakeWidget:
            pk = 1

            class _meta:
                label_lower = "testapp.widget"

        ctx_with_model = SlotContext(
            request=req, kwargs={"object": FakeWidget()}, template_context=Context({})
        )
        assert is_visible(contrib, ctx_with_model) is False
        assert explain_visibility(contrib, ctx_with_model) == (False, ("NO_USER",))
        assert feature_calls == []
        assert visible_calls == 0

        # 3. With user -> permissions pass -> feature_checker returns False -> short-circuits
        class FakeUser:
            is_active = True
            is_authenticated = True

        req.user = FakeUser()
        assert is_visible(contrib, ctx_with_model) is False
        assert explain_visibility(contrib, ctx_with_model) == (
            False,
            ("FEATURE_DISABLED:disabled_mod",),
        )
        assert feature_calls == ["disabled_mod"]  # memoized per (feature, object)
        assert perm_calls == ["testapp.view_widget"]
        assert visible_calls == 0

    conf.reload_conf()


def test_object_aware_memo_and_three_arg_feature_checker() -> None:
    seen_contribs: list[str] = []

    def feat_checker(feature: str, ctx: SlotContext, contrib: Contribution) -> bool:
        seen_contribs.append(f"{contrib.id}:{ctx.kwargs['object'].pk}")
        return ctx.kwargs["object"].pk == 2

    def perm_checker(user: Any, perm: str, ctx: SlotContext) -> bool:
        return ctx.kwargs["object"].pk == 2

    class Obj:
        def __init__(self, pk: int) -> None:
            self.pk = pk

    contrib = Contribution(
        id="testapp.obj_scoped",
        slot="tests.enh.slot",
        template="tests/contrib.html",
        feature="obj_flag",
        permissions=("testapp.view_widget",),
    )

    with override_settings(
        DJSLOTS={"FEATURE_CHECKER": feat_checker, "PERMISSION_CHECKER": perm_checker}
    ):
        conf.reload_conf()
        req = RequestFactory().get("/")
        req.user = object()
        c1 = SlotContext(request=req, kwargs={"object": Obj(1)}, template_context=Context({}))
        c2 = SlotContext(request=req, kwargs={"object": Obj(2)}, template_context=Context({}))
        assert is_visible(contrib, c1) is False
        assert is_visible(contrib, c2) is True
        assert seen_contribs == ["testapp.obj_scoped:2"]

    conf.reload_conf()


def test_multi_auth_backend_bypasses_perm_cache_fast_path() -> None:
    class MultiBackendUser:
        is_active = True
        is_authenticated = True
        is_superuser = False
        _perm_cache = frozenset()

        def has_perm(self, perm: str) -> bool:
            return perm == "testapp.custom_backend_perm"

    contrib = Contribution(
        id="testapp.custom_perm",
        slot="tests.enh.slot",
        template="tests/contrib.html",
        permissions=("testapp.custom_backend_perm",),
    )

    with override_settings(
        AUTHENTICATION_BACKENDS=[
            "django.contrib.auth.backends.ModelBackend",
            "myapp.backends.CustomBackend",
        ],
        DJSLOTS={"PERMISSION_CHECKER": None},
    ):
        conf.reload_conf()
        assert conf.USE_PERM_CACHE_FAST_PATH is False
        req = RequestFactory().get("/")
        req.user = MultiBackendUser()
        ctx = SlotContext(request=req, kwargs={}, template_context=Context({}))
        assert is_visible(contrib, ctx) is True

    conf.reload_conf()


def test_slot_context_receives_slot_name_and_spec() -> None:
    captured: list[tuple[str, str]] = []

    def build_ctx(ctx: SlotContext) -> dict[str, Any]:
        captured.append((ctx.slot_name, str(ctx.spec.meta.get("tag", "")) if ctx.spec else ""))
        return {"text": "ok"}

    spec = SlotSpec(
        name="tests.ctx.meta",
        description="Meta slot",
        template="tests/contrib.html",
        meta={"tag": "hx"},
    )
    snap = build_snapshot(
        slots=[spec],
        contributions=[
            Contribution(id="testapp.meta_c", slot="tests.ctx.meta", context_fn=build_ctx)
        ],
    )
    with override_snapshot(snap):
        out = render_slot("tests.ctx.meta")
    assert "ok" in out or "contrib" in out
    assert captured == [("tests.ctx.meta", "hx")]


def test_default_feature_checker_and_arity_detection(monkeypatch: pytest.MonkeyPatch) -> None:
    import importlib.util
    import sys
    import types

    from django.apps import apps

    assert conf._takes_three_positional_args(lambda *args: True) is True
    assert conf._takes_three_positional_args(123) is False  # type: ignore[arg-type]

    waffle_mod = types.ModuleType("waffle")
    waffle_mod.flag_is_active = lambda req, n: n == "wf_on"  # type: ignore[attr-defined]
    waffle_mod.switch_is_active = lambda n: n == "sw_on"  # type: ignore[attr-defined]
    waffle_mod.sample_is_active = lambda n: n == "sp_on"  # type: ignore[attr-defined]

    flags_pkg = types.ModuleType("flags")
    flags_state = types.ModuleType("flags.state")
    flags_state.flag_enabled = lambda n, request=None: n == "fl_on"  # type: ignore[attr-defined]

    constance_mod = types.ModuleType("constance")
    constance_mod.config = types.SimpleNamespace(BANNER=True)  # type: ignore[attr-defined]

    of_pkg = types.ModuleType("openfeature")
    of_eval = types.ModuleType("openfeature.evaluation_context")
    of_eval.EvaluationContext = lambda targeting_key="anon": targeting_key  # type: ignore[attr-defined]
    of_client = types.SimpleNamespace(
        get_boolean_value=lambda name, default, ctx: name == "of_on" and ctx == "anon"
    )
    of_pkg.api = types.SimpleNamespace(get_client=lambda: of_client)  # type: ignore[attr-defined]

    for mod_name, mod in (
        ("waffle", waffle_mod),
        ("flags", flags_pkg),
        ("flags.state", flags_state),
        ("constance", constance_mod),
        ("openfeature", of_pkg),
        ("openfeature.evaluation_context", of_eval),
    ):
        monkeypatch.setitem(sys.modules, mod_name, mod)

    installed = {"waffle", "flags", "constance"}
    monkeypatch.setattr(apps, "is_installed", lambda name: name in installed)
    monkeypatch.setattr(
        importlib.util, "find_spec", lambda name: object() if name == "openfeature" else None
    )

    with override_settings(DJSLOTS={"FEATURE_CHECKER": None}):
        conf.reload_conf()
        checker = conf.DEFAULT_FEATURE_CHECKER
        assert checker is not None
        req = RequestFactory().get("/")
        ctx = SlotContext(request=req, kwargs={}, template_context=Context({}))
        assert checker("waffle:wf_on", ctx) is True
        assert checker("!switch:sw_on", ctx) is False
        assert checker("sample:sp_on", ctx) is True
        assert checker("flags:fl_on", ctx) is True
        assert checker("constance:BANNER", ctx) is True
        assert checker("of:of_on", ctx) is True
        assert checker("wf_on", ctx) is True
        assert checker("unknown:x", ctx) is False

    conf.reload_conf()


def test_feature_without_checker_emits_w070_and_defaults_enabled() -> None:
    snap = build_snapshot(
        slots=[
            SlotSpec(
                name="tests.enh.slot",
                description="Enhancement slot",
                template="tests/contrib.html",
            )
        ],
        contributions=[
            Contribution(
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
    good = Contribution(
        id="testapp.partial_card",
        slot="tests.enh.partial",
        template="tests/partials_fixture.html#card_snippet",
    )
    missing_partial = Contribution(
        id="testapp.partial_missing",
        slot="tests.enh.partial",
        template="tests/partials_fixture.html#nonexistent_partial",
    )
    snap = build_snapshot(
        slots=[
            SlotSpec(
                name="tests.enh.partial",
                description="Partial slot",
                template="tests/contrib.html",
            )
        ],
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
    contrib = Contribution(
        id="testapp.partial_legacy",
        slot="tests.enh.partial",
        template="tests/partials_fixture.html#card_snippet",
    )
    snap = build_snapshot(
        slots=[
            SlotSpec(
                name="tests.enh.partial",
                description="Partial slot",
                template="tests/contrib.html",
            )
        ],
        contributions=[contrib],
    )
    monkeypatch.setattr(django, "VERSION", (5, 2, 0, "final", 0))
    with override_snapshot(snap):
        msgs = check_djslots()
        assert "djslots.E009" in {m.id for m in msgs}


# ---------------------------------------------------------------------------
# 4. SlotSpec.meta, Context Type Validation, & HTMX Overlay Script Injection
# ---------------------------------------------------------------------------


def test_slot_spec_meta_immutable_and_context_validation_edge_cases(
    caplog: pytest.LogCaptureFixture,
) -> None:
    spec = SlotSpec(
        name="tests.enh.typed",
        description="Typed slot",
        template="tests/contrib.html",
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
        slots=[
            SlotSpec(
                name="tests.enh.htmx",
                description="HTMX slot",
                template="tests/contrib.html",
            )
        ],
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

            # ?slots=0 WITH active cookie injects overlay.js so it can clear the cookie
            req_clear = RequestFactory().get("/?slots=0")
            req_clear.COOKIES["djslots_overlay"] = "1"
            html_clear = render_slot_debug(Context({"request": req_clear}), "tests.enh.htmx")
            assert "overlay.js" in html_clear

    conf.reload_conf()


def test_slot_placeholder_data_and_template_override() -> None:
    from django.template import Template

    spec = SlotSpec(
        name="tests.enh.ph",
        description="Placeholder test",
        template="tests/contrib.html",
        placeholder=lambda _ctx: {"extra_var": "ghost-badge"},
    )
    snap = build_snapshot(slots=[spec], contributions=[])

    with override_settings(DEBUG=True, DJSLOTS={"DEBUG_OVERLAY": True}):
        conf.reload_conf()
        with override_snapshot(snap):
            req_off = RequestFactory().get("/")
            html_off = render_slot_debug(Context({"request": req_off}), "tests.enh.ph")
            assert "ghost-badge" not in html_off
            assert "empty=1" in html_off
            assert 'ids=""' in html_off

            req_on = RequestFactory().get("/?slots=1")
            html_on = render_slot_debug(Context({"request": req_on}), "tests.enh.ph")
            assert "ghost-badge" in html_on
            assert "empty=1" in html_on
            assert 'ids=""' in html_on

            req_cookie = RequestFactory().get("/")
            req_cookie.COOKIES["djslots_overlay"] = "1"
            html_cookie = render_slot_debug(Context({"request": req_cookie}), "tests.enh.ph")
            assert "ghost-badge" in html_cookie

            req_disable = RequestFactory().get("/?slots=0")
            req_disable.COOKIES["djslots_overlay"] = "1"
            html_disable = render_slot_debug(Context({"request": req_disable}), "tests.enh.ph")
            assert "ghost-badge" not in html_disable

    # With a visible contribution -> placeholder NOT rendered, empty=0 and ids populated
    snap_with_contrib = build_snapshot(
        slots=[spec],
        contributions=[
            Contribution(
                id="tests.enh.c1",
                slot="tests.enh.ph",
                template="tests/contrib.html",
                context_fn=lambda _ctx: {"extra_var": "real-badge"},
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
            assert "empty=0" in html_full
            assert 'ids="tests.enh.c1"' in html_full

    # Prod mode: placeholder_in_prod=False omits placeholder; placeholder_in_prod=True renders it
    with override_settings(DEBUG=False, DJSLOTS={"DEBUG_OVERLAY": False}):
        conf.reload_conf()
        with override_snapshot(snap):
            req_on = RequestFactory().get("/?slots=1")
            assert render_slot_prod(Context({"request": req_on}), "tests.enh.ph") == ""

    spec_prod = SlotSpec(
        name="tests.enh.ph_prod",
        description="Prod placeholder",
        template="tests/contrib.html",
        placeholder={"extra_var": "prod-ghost"},
        placeholder_in_prod=True,
    )
    snap_prod = build_snapshot(slots=[spec_prod], contributions=[])
    with override_settings(DEBUG=False, DJSLOTS={"DEBUG_OVERLAY": False}):
        conf.reload_conf()
        with override_snapshot(snap_prod):
            req = RequestFactory().get("/")
            assert "prod-ghost" in render_slot_prod(Context({"request": req}), "tests.enh.ph_prod")

    # Template tag {% slot "name" template="..." %} call-site variant override
    spec_tag = SlotSpec(
        name="tests.enh.ph_tag",
        description="Tag template override",
        template="tests/contrib.html",
        allow_custom_template=False,
        placeholder={"extra_var": "tag-ghost"},
    )
    snap_tag = build_snapshot(slots=[spec_tag], contributions=[])
    with override_settings(DEBUG=True, DJSLOTS={"DEBUG_OVERLAY": True}):
        conf.reload_conf()
        rebind_slot_tag()
        tpl = Template(
            '{% load djslots %}{% slot "tests.enh.ph_tag" '
            'template="tests/partials_fixture.html#card_snippet" title="Ghost Card" %}'
        )
        with override_snapshot(snap_tag):
            req_on = RequestFactory().get("/?slots=1")
            rendered = tpl.render(Context({"request": req_on}))
            assert '<div class="partial-card">Ghost Card</div>' in rendered
            assert "empty=1" in rendered
            assert 'ids=""' in rendered

    conf.reload_conf()
    rebind_slot_tag()


def test_slot_template_partial_and_missing_checks(monkeypatch: pytest.MonkeyPatch) -> None:
    from djslots import checks as djslots_checks

    missing_tpl_spec = SlotSpec(
        name="tests.enh.missing_tpl",
        description="Missing slot tpl",
        template="does_not_exist/ghost.html",
    )
    snap_missing = build_snapshot(slots=[missing_tpl_spec], contributions=[])
    with override_snapshot(snap_missing):
        errs = [e for e in djslots_checks.check_djslots(None) if e.id == "djslots.E003"]
        assert any("does_not_exist/ghost.html" in e.msg for e in errs)

    monkeypatch.setattr(django, "VERSION", (5, 2, 0, "final", 0))
    with pytest.raises(ValueError, match=r"Django >= 6\.0"):
        SlotSpec(
            name="tests.enh.dj5_tpl",
            description="DJ5 partial template",
            template="tests/partials.html#pill",
        )

    conf.reload_conf()
