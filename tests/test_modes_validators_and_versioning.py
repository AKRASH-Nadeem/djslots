"""Tests for template policies, RenderMode (ITEM/LIST/AGGREGATE), validators, and versioning."""

from __future__ import annotations

import logging
from typing import Any

import pytest
from django.template import Context, Template
from django.test import RequestFactory, override_settings
from hypothesis import given
from hypothesis import strategies as st

from djslots import (
    Contribution,
    RenderMode,
    SlotContext,
    SlotSpec,
    Stability,
    conf,
)
from djslots.checks import check_djslots
from djslots.render import render_slot_debug
from djslots.templatetags.djslots import rebind_slot_tag
from djslots.testing import (
    assert_contribution_contract,
    build_snapshot,
    override_snapshot,
    render_slot,
)
from djslots.versioning import parse_version_specifier, validate_slot_version, version_matches

# ---------------------------------------------------------------------------
# 1. Template Policies & SlotSpec Validation
# ---------------------------------------------------------------------------


def test_template_policy_host_enforced_vs_fallback_and_override() -> None:
    # Host template enforced (allow_custom_template=False)
    strict_spec = SlotSpec(
        name="tests.tpl.strict",
        description="Strict host template",
        template="tests/contrib.html",
        allow_custom_template=False,
    )
    ok_contrib = Contribution(
        id="testapp.ok",
        slot="tests.tpl.strict",
        context_fn=lambda _ctx: {"extra_var": "host_used"},
    )
    bad_contrib = Contribution(
        id="testapp.bad_override",
        slot="tests.tpl.strict",
        template="tests/partials_fixture.html#card_snippet",
    )
    snap = build_snapshot(slots=[strict_spec], contributions=[ok_contrib, bad_contrib])

    with override_settings(DEBUG=False, DJSLOTS={"STRICT": False}):
        conf.reload_conf()
        with override_snapshot(snap):
            out = render_slot("tests.tpl.strict")
        assert "host_used" in out
        assert "partial-card" not in out

    with override_settings(DEBUG=True, DJSLOTS={"STRICT": True}):
        conf.reload_conf()
        with override_snapshot(snap), pytest.raises(ValueError, match="disallowed"):
            render_slot("tests.tpl.strict")

    # Default template with allow_custom_template=True (fallback + override)
    flex_spec = SlotSpec(
        name="tests.tpl.flex",
        description="Flexible slot",
        template="tests/contrib.html",
        allow_custom_template=True,
    )
    c_fallback = Contribution(
        id="testapp.fallback",
        slot="tests.tpl.flex",
        context_fn=lambda _ctx: {"extra_var": "from_default"},
    )
    c_custom = Contribution(
        id="testapp.custom",
        slot="tests.tpl.flex",
        template="tests/partials_fixture.html#card_snippet",
    )
    snap_flex = build_snapshot(slots=[flex_spec], contributions=[c_fallback, c_custom])
    with override_settings(DEBUG=False, DJSLOTS={"STRICT": True}):
        conf.reload_conf()
        with override_snapshot(snap_flex):
            out_flex = render_slot("tests.tpl.flex", title="CustomTitle")
        assert "from_default" in out_flex
        assert '<div class="partial-card">CustomTitle</div>' in out_flex

    conf.reload_conf()


def test_slotspec_invariants() -> None:
    with pytest.raises(ValueError, match="items_key"):
        SlotSpec(
            name="tests.bad.key",
            description="Bad",
            template="tests/contrib.html",
            items_key="slot_ctx",
        )
    with pytest.raises(ValueError, match="items_key"):
        SlotSpec(
            name="tests.bad.key2",
            description="Bad",
            template="tests/contrib.html",
            items_key="123bad",
        )
    with pytest.raises(ValueError, match="non-empty 'template'"):
        SlotSpec(
            name="tests.bad.agg1",
            description="Bad",
            template="",
            render_mode=RenderMode.AGGREGATE,
            allow_custom_template=False,
        )
    with pytest.raises(ValueError, match="AGGREGATE requires allow_custom_template=False"):
        SlotSpec(
            name="tests.bad.agg2",
            description="Bad",
            template="tests/agg_list.html",
            render_mode=RenderMode.AGGREGATE,
            allow_custom_template=True,
        )
    with pytest.raises(TypeError, match="must be list\\[dict\\]"):
        SlotSpec(
            name="tests.bad.ph_agg",
            description="Bad placeholder shape",
            template="tests/agg_list.html",
            allow_custom_template=False,
            render_mode=RenderMode.AGGREGATE,
            placeholder={"id": "1"},
        )
    with pytest.raises(TypeError, match="must be dict, list\\[dict\\]"):
        SlotSpec(
            name="tests.bad.ph_item",
            description="Bad item placeholder",
            template="tests/contrib.html",
            placeholder="not_a_dict",  # type: ignore[arg-type]
        )


# ---------------------------------------------------------------------------
# 2. RenderMode.ITEM, LIST, AGGREGATE & Context Validators
# ---------------------------------------------------------------------------


def _item_validator(payload: dict[str, Any]) -> None:
    if "extra_var" not in payload or not isinstance(payload["extra_var"], str):
        raise ValueError("extra_var must be a string")


def test_item_mode_batch_per_item_isolation_and_debug_markers() -> None:
    spec = SlotSpec(
        name="tests.mode.item",
        description="Item batch slot",
        template="tests/contrib.html",
        allow_custom_template=False,
        validator=_item_validator,
    )
    batch_contrib = Contribution(
        id="testapp.batch",
        slot="tests.mode.item",
        context_fn=lambda _ctx: [
            {"extra_var": "first"},
            {"extra_var": 999},  # fails validator
            {"extra_var": "third"},
        ],
    )
    empty_contrib = Contribution(
        id="testapp.empty",
        slot="tests.mode.item",
        context_fn=lambda _ctx: [],
    )
    snap = build_snapshot(slots=[spec], contributions=[batch_contrib, empty_contrib])

    # Non-STRICT prod: bad element isolated, first and third still render
    with override_settings(DEBUG=False, DJSLOTS={"STRICT": False}):
        conf.reload_conf()
        with override_snapshot(snap):
            out_prod = render_slot("tests.mode.item")
    assert "first" in out_prod
    assert "third" in out_prod
    assert "999" not in out_prod

    # STRICT=True raises validator ValueError
    with override_settings(DEBUG=True, DJSLOTS={"STRICT": True}):
        conf.reload_conf()
        with override_snapshot(snap), pytest.raises(ValueError, match="extra_var must be a string"):
            render_slot("tests.mode.item")

    # DEBUG_OVERLAY emits per-item <!--djslots:c--> wrappers
    with override_settings(DEBUG=True, DJSLOTS={"DEBUG_OVERLAY": True, "STRICT": False}):
        conf.reload_conf()
        rebind_slot_tag()
        with override_snapshot(snap):
            req_dbg = RequestFactory().get("/")
            out_dbg = render_slot_debug(Context({"request": req_dbg}), "tests.mode.item")
    assert out_dbg.count('<!--djslots:c id="testapp.batch"') == 3
    assert "djslots-error" in out_dbg
    assert 'visible=1 registered=2 empty=0 mode="item"' in out_dbg

    conf.reload_conf()
    rebind_slot_tag()


def test_list_mode_validator_and_empty_skip() -> None:
    seen_lengths: list[int] = []

    def list_validator(rows: list[dict[str, Any]]) -> None:
        seen_lengths.append(len(rows))
        if len(rows) > 3:
            raise ValueError("too many rows")

    spec = SlotSpec(
        name="tests.mode.list",
        description="List slot",
        template="tests/list_rows.html",
        allow_custom_template=False,
        render_mode=RenderMode.LIST,
        items_key="rows",
        validator=list_validator,
    )
    c_good = Contribution(
        id="testapp.rows_ok",
        slot="tests.mode.list",
        context_fn=lambda _ctx: [{"name": "A"}, {"name": "B"}],
    )
    c_empty = Contribution(
        id="testapp.rows_empty",
        slot="tests.mode.list",
        context_fn=lambda _ctx: [],
    )
    c_bad_type = Contribution(
        id="testapp.rows_dict",
        slot="tests.mode.list",
        context_fn=lambda _ctx: {"name": "not_a_list"},
    )
    snap = build_snapshot(slots=[spec], contributions=[c_good, c_empty, c_bad_type])

    with override_settings(DEBUG=False, DJSLOTS={"STRICT": False}):
        conf.reload_conf()
        with override_snapshot(snap):
            out = render_slot("tests.mode.list")
    assert out.strip() == '<div class="list-wrap"><span>A</span><span>B</span></div>'
    # Empty list skipped validator; only c_good invoked list_validator
    assert seen_lengths == [2]

    # Contract helper works with LIST mode
    assert "<span>A</span>" in assert_contribution_contract(c_good, spec=spec)
    conf.reload_conf()


def test_aggregate_mode_merges_orders_isolates_and_handles_empty() -> None:
    def agg_validator(item: dict[str, Any]) -> None:
        if not item.get("id") or not item.get("label"):
            raise ValueError("id and label required")

    spec = SlotSpec(
        name="tests.mode.agg",
        description="Aggregated list slot",
        template="tests/agg_list.html",
        allow_custom_template=False,
        render_mode=RenderMode.AGGREGATE,
        items_key="items",
        validator=agg_validator,
        placeholder=[{"id": "ph", "label": "No Items Yet"}],
        placeholder_in_prod=True,
    )
    c1 = Contribution(
        id="testapp.b",
        slot="tests.mode.agg",
        weight=20,
        context_fn=lambda _ctx: {"id": "b1", "label": "Second"},
    )
    c2 = Contribution(
        id="testapp.a",
        slot="tests.mode.agg",
        weight=10,
        context_fn=lambda _ctx: [
            {"id": "a1", "label": "First"},
            {"id": "", "label": "Broken"},  # isolated
            {"id": "a2", "label": "First-B"},
        ],
    )
    snap = build_snapshot(slots=[spec], contributions=[c1, c2])

    with override_settings(DEBUG=False, DJSLOTS={"STRICT": False}):
        conf.reload_conf()
        with override_snapshot(snap):
            out = render_slot("tests.mode.agg")
    assert out.strip() == (
        '<ul class="agg-list">'
        '<li data-id="a1">First</li>'
        '<li data-id="a2">First-B</li>'
        '<li data-id="b1">Second</li>'
        "</ul>"
    )

    # Empty aggregate triggers placeholder instead of empty <ul></ul>
    snap_empty = build_snapshot(
        slots=[spec],
        contributions=[
            Contribution(id="testapp.empty", slot="tests.mode.agg", context_fn=lambda _ctx: [])
        ],
    )
    with override_settings(DEBUG=False, DJSLOTS={"STRICT": False}):
        conf.reload_conf()
        with override_snapshot(snap_empty):
            out_empty = render_slot("tests.mode.agg")
    assert '<li data-id="ph">No Items Yet</li>' in out_empty

    # Call-site {% slot ... template="..." %} variant override in AGGREGATE mode
    from django.template import Template

    variant_tpl = Template(
        '{% load djslots %}{% slot "tests.mode.agg" '
        'template="tests/partials_fixture.html#card_snippet" title="AggVariant" %}'
    )
    with override_settings(DEBUG=False, DJSLOTS={"STRICT": False}):
        conf.reload_conf()
        with override_snapshot(snap):
            out_var = variant_tpl.render(Context({"request": RequestFactory().get("/")}))
    assert '<div class="partial-card">AggVariant</div>' in out_var

    assert '<li data-id="b1">Second</li>' in assert_contribution_contract(c1, spec=spec)
    conf.reload_conf()


def test_list_and_aggregate_debug_overlay_paths() -> None:
    def fail_val(_payload: Any) -> None:
        raise ValueError("debug validation failed")

    list_spec = SlotSpec(
        name="tests.dbg.list",
        description="Debug list",
        template="tests/list_rows.html",
        allow_custom_template=False,
        render_mode=RenderMode.LIST,
        items_key="rows",
        validator=fail_val,
    )
    agg_spec = SlotSpec(
        name="tests.dbg.agg",
        description="Debug agg",
        template="tests/agg_list.html",
        allow_custom_template=False,
        render_mode=RenderMode.AGGREGATE,
        validator=fail_val,
    )
    snap = build_snapshot(
        slots=[list_spec, agg_spec],
        contributions=[
            Contribution(
                id="testapp.l_hidden",
                slot="tests.dbg.list",
                visible=lambda _ctx: False,
                context_fn=lambda _ctx: [{"name": "H"}],
            ),
            Contribution(
                id="testapp.l_err",
                slot="tests.dbg.list",
                context_fn=lambda _ctx: [{"name": "X"}],
            ),
            Contribution(
                id="testapp.a_hidden",
                slot="tests.dbg.agg",
                visible=lambda _ctx: False,
                context_fn=lambda _ctx: {"id": "h", "label": "H"},
            ),
            Contribution(
                id="testapp.a_err",
                slot="tests.dbg.agg",
                context_fn=lambda _ctx: {"id": "x", "label": "X"},
            ),
        ],
    )
    req = RequestFactory().get("/")
    with override_settings(DEBUG=True, DJSLOTS={"DEBUG_OVERLAY": True, "STRICT": False}):
        conf.reload_conf()
        with override_snapshot(snap):
            html_list = render_slot_debug(Context({"request": req}), "tests.dbg.list")
            html_agg = render_slot_debug(Context({"request": req}), "tests.dbg.agg")
    assert 'mode="list"' in html_list
    assert "djslots-error" in html_list
    assert 'mode="aggregate"' in html_agg
    assert "djslots-error" in html_agg
    conf.reload_conf()


# ---------------------------------------------------------------------------
# 3. Unambiguous Integer Contract Versioning
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("specifier", "expected_true", "expected_false"),
    [
        (None, [1, 2, 5], []),
        (2, [2], [1, 3]),
        ("2", [2], [1, 3]),
        ("=2", [2], [1, 3]),
        ("==2", [2], [1, 3]),
        ("!=2", [1, 3, 4], [2]),
        (">1", [2, 3], [1]),
        (">=2", [2, 3], [1]),
        ("<3", [1, 2], [3, 4]),
        ("<=3", [1, 2, 3], [4]),
        (">=1, <4, !=2", [1, 3], [2, 4, 5]),
    ],
)
def test_version_specifier_operators(
    specifier: int | str | None, expected_true: list[int], expected_false: list[int]
) -> None:
    for v in expected_true:
        assert version_matches(v, specifier) is True
    for v in expected_false:
        assert version_matches(v, specifier) is False


@pytest.mark.parametrize(
    "bad_spec",
    [
        True,
        False,
        0,
        -1,
        1.5,
        "",
        "   ",
        "0",
        "01",
        "1.2",
        "~=1",
        ">=1,",
        "=1, =2",
        "=2, >=1",
        "=2, !=2",
        "=2, !=3",
        ">1, >=2",
        "<4, <=3",
        "!=2, !=2",
        ">=2, !=1",
        "<3, !=5",
        "<1",
        ">1, <2",
        ">3, <2",
        "<=1, !=1",
        ">=2, <=3, !=2, !=3",
    ],
)
def test_version_specifier_rejects_ambiguities_and_contradictions(bad_spec: Any) -> None:
    with pytest.raises((ValueError, TypeError)):
        parse_version_specifier(bad_spec)


def test_slot_version_validation() -> None:
    assert validate_slot_version(1) == 1
    for bad in (True, False, 0, -2, "1", 1.0):
        with pytest.raises(ValueError):
            validate_slot_version(bad)  # type: ignore[arg-type]


@given(
    low=st.integers(min_value=1, max_value=10),
    span=st.integers(min_value=1, max_value=10),
    v=st.integers(min_value=1, max_value=25),
)
def test_version_range_property(low: int, span: int, v: int) -> None:
    high = low + span
    spec = f">={low}, <={high}"
    assert version_matches(v, spec) is (low <= v <= high)


def test_multi_version_plugin_adapts_via_ctx_slot_version() -> None:
    def multi_ver_ctx(ctx: SlotContext) -> dict[str, Any]:
        if ctx.slot_version == 1:
            return {"extra_var": "v1_payload"}
        return {"extra_var": f"v{ctx.slot_version}_payload"}

    contrib = Contribution(
        id="testapp.multi",
        slot="tests.ver.slot",
        template="tests/contrib.html",
        version=">=1, <=2",
        context_fn=multi_ver_ctx,
    )

    for ver in (1, 2):
        snap = build_snapshot(
            slots=[
                SlotSpec(
                    name="tests.ver.slot",
                    description="Versioned",
                    template="tests/contrib.html",
                    version=ver,
                )
            ],
            contributions=[contrib],
        )
        with override_settings(DEBUG=False, DJSLOTS={"STRICT": True}):
            conf.reload_conf()
            with override_snapshot(snap):
                assert f"v{ver}_payload" in render_slot("tests.ver.slot")

    # Host bumps to v3 -> E011 at check time, isolated in STRICT=False, raises in STRICT=True
    snap_v3 = build_snapshot(
        slots=[
            SlotSpec(
                name="tests.ver.slot",
                description="Versioned",
                template="tests/contrib.html",
                version=3,
            )
        ],
        contributions=[contrib],
    )
    with override_snapshot(snap_v3):
        assert "djslots.E011" in {m.id for m in check_djslots()}

    with override_settings(DEBUG=False, DJSLOTS={"STRICT": False}):
        conf.reload_conf()
        with override_snapshot(snap_v3):
            assert render_slot("tests.ver.slot") == ""

    with override_settings(DEBUG=True, DJSLOTS={"STRICT": True}):
        conf.reload_conf()
        with override_snapshot(snap_v3):
            # v3 slot has no matching contributions (contrib is pinned to >=1, <=2)
            out = render_slot("tests.ver.slot")
            assert "visible=0" in out and "empty=1" in out
            with pytest.raises(ValueError, match="no declared version"):
                render_slot("tests.ver.slot", version=99)

    conf.reload_conf()


# ---------------------------------------------------------------------------
# 4. Lifecycle Governance: Deprecation, Alias Safety, Experimental, Overlay
# ---------------------------------------------------------------------------


def test_deprecation_replacement_and_alias_safety(caplog: pytest.LogCaptureFixture) -> None:
    with pytest.raises(ValueError, match="Invalid alias"):
        SlotSpec(
            name="tests.a.b",
            description="Bad alias",
            template="tests/contrib.html",
            aliases=("bad",),
        )
    with pytest.raises(ValueError, match="own canonical name"):
        SlotSpec(
            name="tests.a.b",
            description="Self alias",
            template="tests/contrib.html",
            aliases=("tests.a.b",),
        )
    with pytest.raises(ValueError, match="duplicate alias"):
        SlotSpec(
            name="tests.a.b",
            description="Dup alias",
            template="tests/contrib.html",
            aliases=("tests.a.old", "tests.a.old"),
        )

    dep_spec = SlotSpec(
        name="tests.old.slot",
        description="Deprecated slot",
        template="tests/contrib.html",
        stability=Stability.DEPRECATED,
        deprecated_in="0.2",
        replacement="tests.new.slot",
        aliases=("tests.legacy.alias",),
    )
    colliding_spec = SlotSpec(
        name="tests.other.slot",
        description="Collides with alias",
        template="tests/contrib.html",
        aliases=("tests.legacy.alias",),
    )
    c_dep = Contribution(
        id="testapp.uses_dep",
        slot="tests.old.slot",
        template="tests/contrib.html",
    )
    c_alias = Contribution(
        id="testapp.uses_alias",
        slot="tests.legacy.alias",
        template="tests/contrib.html",
    )
    snap = build_snapshot(slots=[dep_spec, colliding_spec], contributions=[c_dep, c_alias])

    with override_snapshot(snap):
        msgs = check_djslots()

    e008_msgs = [m for m in msgs if m.id == "djslots.E008"]
    assert any("collides" in m.msg for m in e008_msgs)

    w020_by_id = {m.obj.id: m for m in msgs if m.id == "djslots.W020"}
    assert "deprecated in 0.2" in w020_by_id["testapp.uses_dep"].msg
    assert "tests.new.slot" in w020_by_id["testapp.uses_dep"].msg
    assert (
        w020_by_id["testapp.uses_dep"].hint
        == "Migrate contribution 'testapp.uses_dep' to 'tests.new.slot'."
    )
    assert "tests.old.slot" in w020_by_id["testapp.uses_alias"].msg

    # DEBUG render via alias logs warning once and emits replacement/stability in comment
    req = RequestFactory().get("/")
    with override_settings(DEBUG=True, DJSLOTS={"DEBUG_OVERLAY": True}):
        conf.reload_conf()
        with override_snapshot(snap), caplog.at_level(logging.WARNING, logger="djslots"):
            html1 = render_slot_debug(Context({"request": req}), "tests.legacy.alias")
            render_slot_debug(Context({"request": req}), "tests.legacy.alias")
    alias_warns = [r for r in caplog.records if "deprecated alias" in r.message]
    assert len(alias_warns) == 1
    assert 'stability="deprecated"' in html1
    assert 'replacement="tests.old.slot"' in html1

    conf.reload_conf()


def test_experimental_opt_in_w030_and_overlay_attrs() -> None:
    exp_spec = SlotSpec(
        name="tests.exp.widget",
        description="Experimental",
        template="tests/contrib.html",
        stability=Stability.EXPERIMENTAL,
        version=3,
    )
    c_unack = Contribution(
        id="testapp.unack",
        slot="tests.exp.widget",
        template="tests/contrib.html",
    )
    c_ack = Contribution(
        id="testapp.ack",
        slot="tests.exp.widget",
        template="tests/contrib.html",
        allow_experimental=True,
    )
    snap = build_snapshot(slots=[exp_spec], contributions=[c_unack, c_ack])

    with override_snapshot(snap):
        w030 = [m for m in check_djslots() if m.id == "djslots.W030"]
        assert [m.obj.id for m in w030] == ["testapp.unack"]

    with override_settings(DEBUG=True, DJSLOTS={"DEBUG_OVERLAY": True}):
        conf.reload_conf()
        with override_snapshot(snap):
            req_exp = RequestFactory().get("/")
            html = render_slot_debug(Context({"request": req_exp}), "tests.exp.widget")
    assert 'version=3 stability="experimental"' in html
    conf.reload_conf()


@pytest.mark.django_db
def test_item_mode_context_fn_query_telemetry_and_inspector_batch_aggregation() -> None:
    from django.contrib.auth.models import User
    from django.test import Client

    from djslots.render import clear_debug_events

    clear_debug_events()

    def query_batch(_ctx: SlotContext) -> list[dict[str, Any]]:
        count = User.objects.count()
        return [
            {"extra_var": f"users={count}"},
            {"extra_var": 123},  # fails validator on item 2
            {"extra_var": "tail"},
        ]

    spec = SlotSpec(
        name="tests.telemetry.batch",
        description="Telemetry batch",
        template="tests/contrib.html",
        allow_custom_template=False,
        validator=_item_validator,
    )
    contrib = Contribution(
        id="testapp.qbatch",
        slot="tests.telemetry.batch",
        context_fn=query_batch,
    )
    snap = build_snapshot(slots=[spec], contributions=[contrib])

    req = RequestFactory().get("/")
    with override_settings(DEBUG=True, DJSLOTS={"DEBUG_OVERLAY": True, "STRICT": False}):
        conf.reload_conf()
        with override_snapshot(snap):
            html = render_slot_debug(Context({"request": req}), "tests.telemetry.batch")
            assert "q=1" in html
            resp = Client().get("/__djslots__/")
            assert resp.status_code == 200
            body = resp.content.decode()
            assert "error: ValueError: extra_var must be a string" in body
            assert "<td>1</td>" in body
    clear_debug_events()
    conf.reload_conf()


def test_concurrent_slot_versions_render_and_isolate() -> None:
    def val_v1(ctx: dict[str, Any]) -> None:
        if "v1_key" not in ctx:
            raise ValueError("missing v1_key")

    def val_v2(ctx: dict[str, Any]) -> None:
        if "v2_key" not in ctx:
            raise ValueError("missing v2_key")

    spec_v1 = SlotSpec(
        name="tests.gradual.slot",
        description="Gradual v1",
        template="tests/contrib.html",
        version=1,
        validator=val_v1,
    )
    spec_v2 = SlotSpec(
        name="tests.gradual.slot",
        description="Gradual v2",
        template="tests/contrib.html",
        version=2,
        validator=val_v2,
    )
    spec_v3_exp = SlotSpec(
        name="tests.gradual.slot",
        description="Gradual v3 experimental",
        template="tests/contrib.html",
        version=3,
        stability=Stability.EXPERIMENTAL,
    )

    c_v1 = Contribution(
        id="testapp.only_v1",
        slot="tests.gradual.slot",
        version=1,
        context_fn=lambda _ctx: {"v1_key": "ok", "extra_var": "ONLY_V1"},
    )
    c_v2 = Contribution(
        id="testapp.only_v2",
        slot="tests.gradual.slot",
        version=2,
        context_fn=lambda _ctx: {"v2_key": "ok", "extra_var": "ONLY_V2"},
    )
    c_both = Contribution(
        id="testapp.both_v1_v2",
        slot="tests.gradual.slot",
        version=">=1, <=2",
        context_fn=lambda ctx: (
            {"v1_key": "ok", "extra_var": "BOTH_V1"}
            if ctx.slot_version == 1
            else {"v2_key": "ok", "extra_var": f"BOTH_V{ctx.slot_version}"}
        ),
    )

    snap = build_snapshot(
        slots=[spec_v1, spec_v2, spec_v3_exp],
        contributions=[c_v1, c_v2, c_both],
    )

    # Default version picks highest STABLE (v2), ignoring v3 EXPERIMENTAL
    assert snap.default_versions["tests.gradual.slot"] == 2

    with override_snapshot(snap):
        msgs = check_djslots()
        assert not [m for m in msgs if m.id in {"djslots.E008", "djslots.E011", "djslots.W030"}]

    req = RequestFactory().get("/")
    tpl = Template(
        "{% load djslots %}"
        "V1:[{% slot 'tests.gradual.slot' version=1 %}]"
        "V2:[{% slot 'tests.gradual.slot' version=2 %}]"
        "DEF:[{% slot 'tests.gradual.slot' %}]"
    )
    with override_settings(DEBUG=False, DJSLOTS={"STRICT": True}):
        conf.reload_conf()
        with override_snapshot(snap):
            rendered = tpl.render(Context({"request": req}))
            assert "ONLY_V1" in rendered.split("V2:")[0]
            assert "BOTH_V1" in rendered.split("V2:")[0]
            assert "ONLY_V2" not in rendered.split("V2:")[0]

            v2_part = rendered.split("V2:")[1].split("DEF:")[0]
            assert "ONLY_V2" in v2_part
            assert "BOTH_V2" in v2_part
            assert "ONLY_V1" not in v2_part

            def_part = rendered.split("DEF:")[1]
            assert def_part == v2_part

            with pytest.raises(ValueError, match="no declared version 99"):
                render_slot("tests.gradual.slot", version=99)

    with override_settings(DEBUG=False, DJSLOTS={"STRICT": False}):
        conf.reload_conf()
        with override_snapshot(snap):
            assert render_slot("tests.gradual.slot", version=99) == ""
    conf.reload_conf()


def test_shared_aliases_across_slot_versions_and_e005_per_version() -> None:
    spec_v1 = SlotSpec(
        name="tests.multi.alias",
        description="Alias v1",
        template="tests/contrib.html",
        version=1,
        allow_custom_template=True,
        aliases=("tests.multi.old",),
    )
    spec_v2 = SlotSpec(
        name="tests.multi.alias",
        description="Alias v2",
        template="tests/contrib.html",
        version=2,
        allow_custom_template=False,
        aliases=("tests.multi.old",),
    )
    c_v1_custom = Contribution(
        id="testapp.v1_custom",
        slot="tests.multi.alias",
        template="tests/contrib.html",
        version=1,
    )
    c_v2_custom = Contribution(
        id="testapp.v2_custom",
        slot="tests.multi.alias",
        template="tests/contrib.html",
        version=2,
    )
    snap = build_snapshot(slots=[spec_v1, spec_v2], contributions=[c_v1_custom, c_v2_custom])
    assert not snap.alias_collisions
    assert not snap.duplicate_slots

    with override_snapshot(snap):
        msgs = check_djslots()
    e005_msgs = [m for m in msgs if m.id == "djslots.E005"]
    assert len(e005_msgs) == 1
    assert e005_msgs[0].obj is c_v2_custom
