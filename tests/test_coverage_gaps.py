"""Additional unit tests covering edge cases and 100% branch coverage for registry & visibility."""

from __future__ import annotations

import json
from io import StringIO

import pytest
from django.contrib.auth.models import AnonymousUser
from django.core.management import call_command
from django.template import Context
from django.test import RequestFactory

from djslots import (
    Contribution,
    SlotContext,
    SlotSpec,
    declare,
)
from djslots.registry import (
    EMPTY_SNAPSHOT,
    RegistryBuilder,
    RegistryFrozenError,
    begin_discovery,
    finalize_discovery,
)
from djslots.testing import build_snapshot, override_snapshot
from djslots.visibility import explain_visibility, is_visible
from tests.testapp.models import Widget


def test_registry_builder_edges() -> None:
    builder = RegistryBuilder()
    spec = SlotSpec(name="tests.edge.slot", description="Edge", template="tests/contrib.html")
    builder.add_slot(spec)
    # Identical duplicate spec is idempotent (not added to duplicate_slots)
    builder.add_slot(spec)

    c1 = Contribution(
        id="testapp.dup", slot="tests.edge.slot", template="tests/contrib.html"
    )
    c2 = Contribution(
        id="testapp.dup", slot="tests.edge.slot", template="tests/contrib.html"
    )
    builder.add_contribution(c1)
    builder.add_contribution(c2)

    snap = builder.freeze()
    assert builder.closed is True
    assert snap.duplicate_slots == ()
    assert snap.duplicate_ids == (c2,)

    with pytest.raises(RegistryFrozenError):
        builder.add_slot(spec)
    with pytest.raises(RegistryFrozenError):
        builder.add_contribution(c1)

    # begin_discovery / finalize_discovery when _builder is None
    import djslots.registry as reg

    prev_builder = reg._builder
    prev_snap = reg._snapshot
    try:
        reg._builder = None
        assert finalize_discovery() is EMPTY_SNAPSHOT
        b = begin_discovery()
        declare(SlotSpec(name="tests.temp.slot", description="Temp", template="tests/contrib.html"))
        s = finalize_discovery()
        assert "tests.temp.slot" in s.slots
        assert b.closed is True
    finally:
        reg._builder = prev_builder
        reg._snapshot = prev_snap


def test_visibility_all_branches() -> None:
    req_no_user = RequestFactory().get("/")
    if hasattr(req_no_user, "user"):
        delattr(req_no_user, "user")

    ctx_no_user = SlotContext(request=req_no_user, kwargs={}, template_context=Context({}))

    c_perm = Contribution(
        id="testapp.perm_req",
        slot="tests.page.main",
        template="tests/contrib.html",
        permissions=("testapp.view_widget",),
    )
    assert is_visible(c_perm, ctx_no_user) is False
    assert explain_visibility(c_perm, ctx_no_user) == (False, ("NO_USER",))

    req_anon = RequestFactory().get("/")
    req_anon.user = AnonymousUser()
    ctx_anon = SlotContext(request=req_anon, kwargs={}, template_context=Context({}))
    assert is_visible(c_perm, ctx_anon) is False
    assert explain_visibility(c_perm, ctx_anon) == (
        False,
        ("PERMISSION_DENIED:testapp.view_widget",),
    )

    assert is_visible(c_perm, ctx_anon) is False
    assert explain_visibility(c_perm, ctx_anon) == (
        False,
        ("PERMISSION_DENIED:testapp.view_widget",),
    )

    c_model = Contribution(
        id="testapp.model_req",
        slot="tests.page.main",
        template="tests/contrib.html",
        models=("testapp.widget",),
    )
    assert explain_visibility(c_model, ctx_anon) == (False, ("MODEL_MISMATCH",))

    c_pred_false = Contribution(
        id="testapp.pred_false",
        slot="tests.page.main",
        template="tests/contrib.html",
        visible=lambda _ctx: False,
    )
    assert is_visible(c_pred_false, ctx_anon) is False
    assert explain_visibility(c_pred_false, ctx_anon) == (False, ("PREDICATE_FALSE",))

    c_pred_true = Contribution(
        id="testapp.pred_true",
        slot="tests.page.main",
        template="tests/contrib.html",
        visible=lambda _ctx: True,
    )
    assert is_visible(c_pred_true, ctx_anon) is True
    assert explain_visibility(c_pred_true, ctx_anon) == (True, ())

    class AllowUser:
        def has_perm(self, perm: str) -> bool:
            return True

    req_ok = RequestFactory().get("/")
    req_ok.user = AllowUser()  # type: ignore[assignment]
    ctx_ok = SlotContext(
        request=req_ok, kwargs={"object": Widget(name="W")}, template_context=Context({})
    )
    assert explain_visibility(c_perm, ctx_ok) == (True, ())
    assert explain_visibility(c_perm, ctx_ok) == (True, ())


def test_declarations_and_contributions_validation() -> None:
    with pytest.raises(ValueError, match="Invalid slot name"):
        SlotSpec(name="badname", description="Nope", template="tests/contrib.html")
    with pytest.raises(ValueError, match="non-empty description"):
        SlotSpec(name="tests.valid.name", description="   ", template="tests/contrib.html")
    with pytest.raises(ValueError, match="non-empty 'template'"):
        SlotSpec(name="tests.no.tpl", description="Bad", template="")
    spec = SlotSpec(
        name="tests.valid.name",
        description="Valid",
        template="tests/contrib.html",
        context={"object": Widget},
    )
    assert spec.context["object"] is Widget

    with pytest.raises(ValueError, match="non-empty 'template'"):
        SlotSpec(
            name="tests.no.tpl",
            description="Bad",
            template="   ",
            allow_custom_template=False,
        )

    with pytest.raises(TypeError, match="validator must be callable"):
        SlotSpec(
            name="tests.bad.val",
            description="Bad",
            template="tests/contrib.html",
            validator="nope",  # type: ignore[arg-type]
        )

    # SlotContext __getitem__ and get
    ctx = SlotContext(
        request=RequestFactory().get("/"), kwargs={"a": 1}, template_context=Context({"b": 2})
    )
    assert ctx["a"] == 1
    assert ctx["b"] == 2
    assert ctx.get("a") == 1
    assert ctx.get("b") == 2
    assert ctx.get("missing", 99) == 99


def test_commands_text_and_json_formats() -> None:
    snap = build_snapshot(
        slots=[SlotSpec(name="tests.page.main", description="Main", template="tests/contrib.html")],
        contributions=[
            Contribution(
                id="testapp.g", slot="tests.page.main", template="tests/contrib.html"
            ),
        ],
    )
    with override_snapshot(snap):
        out_text = StringIO()
        call_command("list_slots", stdout=out_text)
        assert "tests.page.main" in out_text.getvalue()
        assert "testapp.g" in out_text.getvalue()

        out_unused_text = StringIO()
        call_command("list_slots", "--unused", stdout=out_unused_text)
        assert "No matching slots found." in out_unused_text.getvalue()

        out_cat_json = StringIO()
        call_command("export_slot_catalog", "--format", "json", stdout=out_cat_json)
        parsed = json.loads(out_cat_json.getvalue())
        assert parsed[0]["name"] == "tests.page.main"
