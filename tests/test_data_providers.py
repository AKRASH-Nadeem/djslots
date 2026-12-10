"""Typed provider resolution and host-rendered slot data tests."""

from __future__ import annotations

from dataclasses import dataclass

import pytest
from django.template import Context, Template
from django.test import RequestFactory, override_settings

from djslots import DataItem, DataProviderContribution, SlotContext, SlotSpec, conf
from djslots.data import build_slot_data
from djslots.render import clear_debug_events, get_debug_events
from djslots.testing import assert_no_lazy_queries, build_snapshot, override_snapshot


@dataclass(frozen=True)
class Card:
    title: str


def _ctx() -> SlotContext:
    request = RequestFactory().get("/")
    return SlotContext(request=request, kwargs={}, template_context=Context({"request": request}))


def test_provider_can_return_multiple_typed_values_and_sort_deterministically() -> None:
    snapshot = build_snapshot(
        slots=[
            SlotSpec(
                name="tests.dashboard.cards",
                description="Cards",
                kinds={DataProviderContribution},
                data_type=Card,
            )
        ],
        contributions=[
            DataProviderContribution(
                id="plugin.zed",
                slot="tests.dashboard.cards",
                weight=20,
                provide=lambda _ctx: [DataItem(key="z", value=Card("Z"))],
            ),
            DataProviderContribution(
                id="plugin.alpha",
                slot="tests.dashboard.cards",
                weight=10,
                provide=lambda _ctx: [
                    DataItem(key="second", weight=20, value=Card("Second")),
                    DataItem(key="first", weight=10, value=Card("First")),
                ],
            ),
        ],
    )
    with override_snapshot(snapshot), assert_no_lazy_queries():
        result = build_slot_data("tests.dashboard.cards", _ctx())

    assert [item.key for item in result] == ["first", "second", "z"]
    assert all(isinstance(item.value, Card) for item in result)
    assert result[0].id == "plugin.alpha:first"


def test_provider_template_tag_escapes_host_rendered_values() -> None:
    snapshot = build_snapshot(
        slots=[
            SlotSpec(
                name="tests.dashboard.cards",
                description="Cards",
                kinds={DataProviderContribution},
                data_type=Card,
            )
        ],
        contributions=[
            DataProviderContribution(
                id="plugin.cards",
                slot="tests.dashboard.cards",
                provide=lambda _ctx: [DataItem(key="one", value=Card("<unsafe>"))],
            )
        ],
    )
    template = Template(
        '{% load djslots %}{% slot_data "tests.dashboard.cards" as cards %}'
        "{% for item in cards %}{{ item.value.title }}{% endfor %}"
    )
    with override_snapshot(snapshot):
        output = template.render(Context({"request": _ctx().request}))
    assert output == "&lt;unsafe&gt;"


def test_provider_type_mismatch_is_isolated_or_strict() -> None:
    snapshot = build_snapshot(
        slots=[
            SlotSpec(
                name="tests.dashboard.cards",
                description="Cards",
                kinds={DataProviderContribution},
                data_type=Card,
            )
        ],
        contributions=[
            DataProviderContribution(
                id="plugin.bad",
                slot="tests.dashboard.cards",
                provide=lambda _ctx: [
                    DataItem(key="valid-before-error", value=Card("Partial")),
                    DataItem(key="wrong", value="not a card"),
                ],
            ),
            DataProviderContribution(
                id="plugin.good",
                slot="tests.dashboard.cards",
                provide=lambda _ctx: [DataItem(key="ok", value=Card("OK"))],
            ),
        ],
    )
    with override_settings(DEBUG=False, DJSLOTS={"STRICT": False}):
        conf.reload_conf()
        with override_snapshot(snapshot):
            result = build_slot_data("tests.dashboard.cards", _ctx())
    assert [item.key for item in result] == ["ok"]

    with override_settings(DEBUG=True, DJSLOTS={"STRICT": True}):
        conf.reload_conf()
        with override_snapshot(snapshot), pytest.raises(TypeError, match="requires Card"):
            build_slot_data("tests.dashboard.cards", _ctx())
    conf.reload_conf()


def test_provider_can_return_empty_list_and_duplicate_keys_are_rejected() -> None:
    snapshot = build_snapshot(
        slots=[
            SlotSpec(
                name="tests.dashboard.cards",
                description="Cards",
                kinds={DataProviderContribution},
                data_type=Card,
            )
        ],
        contributions=[
            DataProviderContribution(
                id="plugin.empty",
                slot="tests.dashboard.cards",
                provide=lambda _ctx: [],
            )
        ],
    )
    with override_snapshot(snapshot):
        assert build_slot_data("tests.dashboard.cards", _ctx()) == []

    duplicate = DataProviderContribution(
        id="plugin.duplicate",
        slot="tests.dashboard.cards",
        provide=lambda _ctx: [
            DataItem(key="same", value=Card("A")),
            DataItem(key="same", value=Card("B")),
        ],
    )
    invalid_snapshot = build_snapshot(
        slots=[
            SlotSpec(
                name="tests.dashboard.cards",
                description="Cards",
                kinds={DataProviderContribution},
                data_type=Card,
            )
        ],
        contributions=[duplicate],
    )
    with override_settings(DEBUG=True, DJSLOTS={"STRICT": True}):
        conf.reload_conf()
        with override_snapshot(invalid_snapshot), pytest.raises(ValueError, match="duplicate key"):
            build_slot_data("tests.dashboard.cards", _ctx())
    conf.reload_conf()


def test_debug_provider_events_are_visible_to_inspector() -> None:
    provider = DataProviderContribution(
        id="plugin.cards",
        slot="tests.dashboard.cards",
        provide=lambda _ctx: [DataItem(key="one", value=Card("One"))],
    )
    snapshot = build_snapshot(
        slots=[
            SlotSpec(
                name="tests.dashboard.cards",
                description="Cards",
                kinds={DataProviderContribution},
                data_type=Card,
            )
        ],
        contributions=[provider],
    )
    clear_debug_events()
    with override_settings(DEBUG=True, DJSLOTS={"STRICT": True}):
        conf.reload_conf()
        with override_snapshot(snapshot):
            build_slot_data("tests.dashboard.cards", _ctx())
    event = next(event for event in get_debug_events() if event.contribution_id == provider.id)
    assert event.visible is True
    assert event.error == ""
    assert event.duration_ms >= 0
    conf.reload_conf()
