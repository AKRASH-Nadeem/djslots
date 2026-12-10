"""Mandatory tests 9, 10, 14, 15 + security, CallableContribution, and N+1 guard."""

from __future__ import annotations

import logging

import pytest
from django.template import Context, Template
from django.test import RequestFactory, override_settings
from django.utils.safestring import mark_safe

from djslots import (
    Action,
    CallableContribution,
    SlotSpec,
    TemplateContribution,
    conf,
)
from djslots.signals import contribution_failed
from djslots.templatetags.djslots import rebind_slot_tag
from djslots.testing import (
    assert_contribution_contract,
    build_snapshot,
    override_snapshot,
    render_slot,
)


def _boom(_ctx):  # type: ignore[no-untyped-def]
    raise RuntimeError("boom!")


def test_strict_modes(caplog: pytest.LogCaptureFixture) -> None:
    snap = build_snapshot(
        slots=[SlotSpec(name="tests.page.main", description="Main")],
        contributions=[
            CallableContribution(
                id="testapp.broken",
                slot="tests.page.main",
                render=_boom,
            ),
            CallableContribution(
                id="testapp.healthy",
                slot="tests.page.main",
                render=lambda _ctx: mark_safe("<span>ok</span>"),
            ),
        ],
    )

    received: list[str] = []

    def _on_fail(sender, contribution, slot, exc, request, **kwargs):  # type: ignore[no-untyped-def]
        received.append(f"{contribution.id}:{slot}:{type(exc).__name__}")

    contribution_failed.connect(_on_fail)
    try:
        with override_settings(DEBUG=True, DJSLOTS={"STRICT": True}):
            conf.reload_conf()
            with override_snapshot(snap), pytest.raises(RuntimeError, match="boom!"):
                render_slot("tests.page.main")

        with override_settings(DEBUG=False, DJSLOTS={"STRICT": False}):
            conf.reload_conf()
            with override_snapshot(snap), caplog.at_level(logging.ERROR, logger="djslots"):
                out = render_slot("tests.page.main")
        assert out == "<span>ok</span>"
        assert "testapp.broken:tests.page.main:RuntimeError" in received

        with override_settings(DEBUG=True, DJSLOTS={"STRICT": False}):
            conf.reload_conf()
            with override_snapshot(snap):
                out_debug = render_slot("tests.page.main")
        assert "djslots-error" in out_debug
        assert "<span>ok</span>" in out_debug
    finally:
        contribution_failed.disconnect(_on_fail)
        conf.reload_conf()


def test_debug_off_emits_nothing() -> None:
    snap = build_snapshot(
        slots=[SlotSpec(name="tests.page.main", description="Main")],
        contributions=[
            CallableContribution(
                id="testapp.plain",
                slot="tests.page.main",
                render=lambda _ctx: mark_safe("<b>hi</b>"),
            )
        ],
    )
    req = RequestFactory().get("/?slots=1")
    tpl = Template('{% load djslots %}<div>{% slot "tests.page.main" %}</div>')

    with override_settings(DEBUG=False):
        conf.reload_conf()
        rebind_slot_tag()
        with override_snapshot(snap):
            prod_out = tpl.render(Context({"request": req}))

    assert prod_out == "<div><b>hi</b></div>"
    assert "<!--djslots:" not in prod_out
    assert "overlay.js" not in prod_out

    with override_settings(DEBUG=True, DJSLOTS={"DEBUG_OVERLAY": True}):
        conf.reload_conf()
        rebind_slot_tag()
        with override_snapshot(snap):
            debug_out = tpl.render(Context({"request": req}))
    assert "<!--djslots:start" in debug_out
    assert "overlay.js" in debug_out

    # Restore conf
    conf.reload_conf()
    rebind_slot_tag()


def test_href_scheme_validation() -> None:
    Action(id="testapp.ok1", slot="tests.page.main", label="OK", href="/relative/path")
    Action(id="testapp.ok2", slot="tests.page.main", label="OK", href="https://example.com")
    Action(id="testapp.ok3", slot="tests.page.main", label="OK", href="http://example.com")

    with pytest.raises(ValueError, match=r"Action\.href"):
        Action(id="testapp.xss1", slot="tests.page.main", label="Bad", href="javascript:alert(1)")

    with pytest.raises(ValueError, match=r"Action\.href"):
        Action(id="testapp.xss2", slot="tests.page.main", label="Bad", href="data:text/html,hi")

    for unsafe_href in ("//evil.example/path", "/\\\\evil.example", "/path\nnext"):
        with pytest.raises(ValueError, match=r"Action\.href"):
            Action(
                id="testapp.unsafe_href",
                slot="tests.page.main",
                label="Bad",
                href=unsafe_href,
            )


def test_partial_syntax_allowed_on_django_6(monkeypatch: pytest.MonkeyPatch) -> None:
    import django

    c = TemplateContribution(
        id="testapp.partial",
        slot="tests.page.main",
        template="tests/contrib.html#card",
    )
    assert c.template == "tests/contrib.html#card"

    monkeypatch.setattr(django, "VERSION", (5, 2, 0, "final", 0))
    with pytest.raises(ValueError, match=r"partial addressing requires Django >= 6\.0"):
        TemplateContribution(
            id="testapp.partial_old",
            slot="tests.page.main",
            template="tests/contrib.html#card",
        )


def test_callable_non_safestring_escaped_in_prod_and_raises_in_debug() -> None:
    bad_callable = CallableContribution(
        id="testapp.raw_str",
        slot="tests.page.main",
        render=lambda _ctx: "<script>alert(1)</script>",  # type: ignore[arg-type, return-value]
    )
    snap = build_snapshot(
        slots=[SlotSpec(name="tests.page.main", description="Main")],
        contributions=[bad_callable],
    )
    with override_settings(DEBUG=False, DJSLOTS={"STRICT": False}):
        conf.reload_conf()
        with override_snapshot(snap):
            out = render_slot("tests.page.main")
    assert out == "&lt;script&gt;alert(1)&lt;/script&gt;"

    with override_settings(DEBUG=True, DJSLOTS={"STRICT": True}):
        conf.reload_conf()
        with override_snapshot(snap), pytest.raises(TypeError, match="SafeString"):
            render_slot("tests.page.main")
    conf.reload_conf()


def test_n_plus_one_guard_warns_once(caplog: pytest.LogCaptureFixture) -> None:
    snap = build_snapshot(
        slots=[SlotSpec(name="tests.row.slot", description="Row")],
        contributions=[],
    )
    req = RequestFactory().get("/")
    with override_settings(
        DEBUG=True, DJSLOTS={"DEBUG_OVERLAY": True, "MAX_SLOT_RENDERS_PER_REQUEST": 3}
    ):
        conf.reload_conf()
        rebind_slot_tag()
        with override_snapshot(snap), caplog.at_level(logging.WARNING, logger="djslots"):
            for _ in range(10):
                render_slot("tests.row.slot", request=req)
    warnings = [r for r in caplog.records if "likely inside a loop" in r.message]
    assert len(warnings) == 1
    conf.reload_conf()
    rebind_slot_tag()


@pytest.mark.django_db
def test_assert_contribution_contract_helper() -> None:
    c = TemplateContribution(
        id="testapp.good",
        slot="tests.page.main",
        template="tests/contrib.html",
        context_fn=lambda _ctx: {"extra_var": "contract_ok"},
    )
    html = assert_contribution_contract(c)
    assert "contract_ok" in html
