"""Slot declarations for the ISP CRM host."""

from __future__ import annotations

from typing import Any

from djslots import RenderMode, SlotSpec, Stability, declare


def _validate_nav_item(item: dict[str, Any]) -> None:
    if not item.get("label") or not item.get("url"):
        raise ValueError("Nav item requires non-empty 'label' and 'url'.")


def _validate_action_item(item: dict[str, Any]) -> None:
    if not item.get("label") or not item.get("url"):
        raise ValueError("Action item requires non-empty 'label' and 'url'.")


def _validate_kpi_card(item: dict[str, Any]) -> None:
    if not item.get("title") or "value" not in item:
        raise ValueError("KPI card requires 'title' and 'value'.")


def _validate_activity_list(events: list[dict[str, Any]]) -> None:
    if len(events) > 10:
        raise ValueError("Activity feed supports at most 10 events per contribution.")
    for ev in events:
        if not ev.get("actor") or not ev.get("summary"):
            raise ValueError("Each activity event requires 'actor' and 'summary'.")


declare(
    SlotSpec(
        name="crm.nav.main",
        description="Primary sidebar navigation menu (AGGREGATE host-templated).",
        template="crm_core/partials/nav_menu.html",
        allow_custom_template=False,
        render_mode=RenderMode.AGGREGATE,
        items_key="items",
        validator=_validate_nav_item,
        stability=Stability.STABLE,
        since="0.1",
    )
)
declare(
    SlotSpec(
        name="crm.page.header.actions",
        description="Top-right page header action buttons.",
        template="crm_core/partials/action_buttons.html",
        allow_custom_template=False,
        render_mode=RenderMode.AGGREGATE,
        items_key="actions",
        validator=_validate_action_item,
        stability=Stability.STABLE,
        since="0.1",
    )
)
declare(
    SlotSpec(
        name="crm.customer.detail.sidebar",
        description="Panels displayed in the customer detail sidebar.",
        template="crm_core/partials/default_widget.html",
        allow_custom_template=True,
        context={"object": object},
        stability=Stability.STABLE,
        since="0.1",
    )
)
declare(
    SlotSpec(
        name="crm.customer.detail.actions",
        description="Per-customer action buttons on the customer detail page.",
        template="crm_core/partials/action_buttons.html",
        allow_custom_template=False,
        render_mode=RenderMode.AGGREGATE,
        items_key="actions",
        validator=_validate_action_item,
        context={"object": object},
        stability=Stability.STABLE,
        since="0.1",
    )
)
declare(
    SlotSpec(
        name="crm.customer.list.row_actions",
        description="Row-level actions in the customer table.",
        template="crm_core/partials/row_action_links.html",
        allow_custom_template=False,
        render_mode=RenderMode.AGGREGATE,
        items_key="actions",
        validator=_validate_action_item,
        context={"object": object},
        stability=Stability.STABLE,
        since="0.1",
    )
)
declare(
    SlotSpec(
        name="crm.dashboard.widgets",
        description="Dashboard summary cards.",
        template="crm_core/partials/default_widget.html",
        allow_custom_template=True,
        stability=Stability.STABLE,
        since="0.1",
    )
)
declare(
    SlotSpec(
        name="crm.dashboard.subscriber_cards",
        description="Subscriber overview KPI cards (legacy v1 contract).",
        template="crm_core/partials/kpi_card.html",
        allow_custom_template=True,
        render_mode=RenderMode.ITEM,
        validator=_validate_kpi_card,
        version=1,
        stability=Stability.DEPRECATED,
        deprecated_in="0.2",
        replacement="crm.dashboard.subscriber_cards (v2)",
        since="0.1",
    )
)
declare(
    SlotSpec(
        name="crm.dashboard.subscriber_cards",
        description="Subscriber overview KPI cards (host-template batch & custom overrides).",
        template="crm_core/partials/kpi_card.html",
        allow_custom_template=True,
        render_mode=RenderMode.ITEM,
        validator=_validate_kpi_card,
        version=2,
        stability=Stability.STABLE,
        since="0.1",
    )
)
declare(
    SlotSpec(
        name="crm.dashboard.subscriber_cards",
        description="Subscriber overview KPI cards (experimental v3 preview).",
        template="crm_core/partials/kpi_card.html",
        allow_custom_template=True,
        render_mode=RenderMode.ITEM,
        validator=_validate_kpi_card,
        version=3,
        stability=Stability.EXPERIMENTAL,
        since="0.2",
    )
)
declare(
    SlotSpec(
        name="crm.dashboard.activity_feed",
        description="Live activity feed (LIST mode, experimental).",
        template="crm_core/partials/activity_feed.html",
        allow_custom_template=False,
        render_mode=RenderMode.LIST,
        items_key="events",
        validator=_validate_activity_list,
        stability=Stability.EXPERIMENTAL,
        since="0.2",
    )
)
declare(
    SlotSpec(
        name="crm.dashboard.alerts",
        description="SLA breach alert banner (LIST mode with production empty-state placeholder).",
        template="crm_core/partials/alert_empty.html",
        allow_custom_template=False,
        render_mode=RenderMode.LIST,
        items_key="alerts",
        placeholder=[
            {
                "title": "All Systems Nominal",
                "detail": "Zero active SLA breaches (rendered via placeholder_in_prod=True).",
            }
        ],
        placeholder_in_prod=True,
        stability=Stability.STABLE,
        since="0.2",
    )
)
declare(
    SlotSpec(
        name="crm.dashboard.legacy_banner",
        description="Legacy dashboard notice slot (deprecated).",
        template="crm_core/partials/legacy_banner.html",
        allow_custom_template=False,
        stability=Stability.DEPRECATED,
        deprecated_in="0.2",
        replacement="crm.dashboard.widgets",
        aliases=("crm.dashboard.old_banner",),
    )
)
declare(
    SlotSpec(
        name="crm.customer.header.badges",
        description="Status badges next to the customer name in the detail header.",
        template="crm_core/partials/badge.html",
        allow_custom_template=True,
        context={"object": object},
        placeholder={"label": "+ Badge Slot"},
        stability=Stability.STABLE,
        since="0.1",
    )
)
declare(
    SlotSpec(
        name="crm.customer.detail.dropdown_actions",
        description="Dropdown menu items inside the customer 'More' menu.",
        template="crm_core/partials/default_dropdown_item.html",
        allow_custom_template=True,
        context={"object": object},
        stability=Stability.STABLE,
        since="0.1",
    )
)
declare(
    SlotSpec(
        name="crm.customer.list.inline_actions",
        description="Compact inline icon action buttons in the customer table row.",
        template="crm_core/partials/default_inline_action.html",
        allow_custom_template=True,
        context={"object": object},
        stability=Stability.STABLE,
        since="0.1",
    )
)
