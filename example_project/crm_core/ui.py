"""Core navigation and dashboard KPI contributions for crm_core."""

from __future__ import annotations

from django.urls import reverse

from djslots import Contribution, SlotContext, contribute


def _nav_items(ctx: SlotContext) -> list[dict[str, object]]:
    path = ctx.request.path
    dash_url = reverse("crm_core:dashboard")
    cust_url = reverse("crm_core:customer_list")
    return [
        {"label": "Dashboard", "url": dash_url, "active": path == dash_url},
        {"label": "Customers", "url": cust_url, "active": path.startswith(cust_url)},
    ]


def _kpi_batch(_ctx: SlotContext) -> list[dict[str, object]]:
    return [
        {"title": "Total Subscribers", "value": "1,248", "subtitle": "+12% MoM"},
        {"title": "Active Plans", "value": "1,190", "color": "#16a34a"},
        {"title": "Past Due", "value": "58", "color": "#dc2626"},
    ]


contribute(
    Contribution(
        id="crm_core.nav_main",
        slot="crm.nav.main",
        context_fn=_nav_items,
        weight=10,
    )
)
contribute(
    Contribution(
        id="crm_core.subscriber_kpis_batch",
        slot="crm.dashboard.subscriber_cards",
        context_fn=_kpi_batch,
        version=">=1, <=2",
        weight=10,
    )
)
contribute(
    Contribution(
        id="crm_core.legacy_banner_notice",
        slot="crm.dashboard.legacy_banner",
        context_fn=lambda _ctx: {
            "message": (
                "Using deprecated slot crm.dashboard.legacy_banner "
                "(migrate to crm.dashboard.widgets)."
            )
        },
        weight=10,
    )
)
