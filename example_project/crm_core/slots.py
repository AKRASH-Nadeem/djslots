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


ALLOWED_HX_METHODS = {"get", "post", "delete"}
ALLOWED_HX_SWAPS = {"innerHTML", "outerHTML", "beforeend", "none"}
ALLOWED_HX_TARGETS = {"#customer-main", "#customer-sidebar", "#toast-region"}


def _validate_hx_action(item: dict[str, Any]) -> None:
    if not item.get("label") or not item.get("url"):
        raise ValueError("HTMX action requires non-empty 'label' and 'url'.")
    url = str(item["url"])
    if not url.startswith("/") or url.startswith("//"):
        raise ValueError("HTMX action 'url' must be a same-origin path.")
    if item.get("method", "get") not in ALLOWED_HX_METHODS:
        raise ValueError(f"HTMX action 'method' must be one of {sorted(ALLOWED_HX_METHODS)}.")
    if item.get("swap", "innerHTML") not in ALLOWED_HX_SWAPS:
        raise ValueError("Unsupported 'swap' in HTMX action.")
    if item.get("target", "#customer-main") not in ALLOWED_HX_TARGETS:
        raise ValueError("Unsupported 'target' in HTMX action.")
    if "vals" in item and not isinstance(item["vals"], dict):
        raise TypeError("HTMX action 'vals' must be a dict.")


def _validate_asset(item: dict[str, Any]) -> None:
    if item.get("kind") not in {"js", "css"} or not item.get("path"):
        raise ValueError("Asset requires kind in {'js', 'css'} and non-empty 'path'.")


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
        meta={
            "htmx_refresh": True,
            "object_model": "crm_core.customer",
            "refresh_event": "customer-sidebar-refresh",
        },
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
declare(
    SlotSpec(
        name="crm.customer.detail.hx_actions",
        description="Host-owned HTMX action buttons on customer detail (AGGREGATE).",
        template="crm_core/partials/hx_action_bar.html",
        allow_custom_template=False,
        render_mode=RenderMode.AGGREGATE,
        items_key="actions",
        validator=_validate_hx_action,
        context={"object": object},
        stability=Stability.STABLE,
        since="0.3",
        meta={"targets": sorted(ALLOWED_HX_TARGETS)},
    )
)
declare(
    SlotSpec(
        name="crm.page.banners",
        description="Global top-of-page notification banners (constance / django-flags).",
        template="crm_core/partials/banner.html",
        allow_custom_template=True,
        stability=Stability.STABLE,
        since="0.3",
    )
)
declare(
    SlotSpec(
        name="crm.page.assets",
        description="Static JS/CSS assets contributed by plugins.",
        template="crm_core/partials/assets.html",
        allow_custom_template=False,
        render_mode=RenderMode.AGGREGATE,
        items_key="assets",
        validator=_validate_asset,
        stability=Stability.STABLE,
        since="0.3",
    )
)
