"""Core navigation and dashboard KPI contributions for crm_core."""

from __future__ import annotations

from django.db.models import Count
from django.urls import reverse

from crm_core.models import Customer
from djslots import Contribution, SlotContext, contribute


def _nav_items(ctx: SlotContext) -> list[dict[str, object]]:
    path = ctx.request.path
    dash_url = reverse("crm_core:dashboard")
    cust_url = reverse("crm_core:customer_list")
    return [
        {"label": "Dashboard", "url": dash_url, "active": path == dash_url},
        {"label": "Customers", "url": cust_url, "active": path.startswith(cust_url)},
    ]


def _kpi_batch(ctx: SlotContext) -> list[dict[str, object]]:
    rows = Customer.objects.values("status").annotate(total=Count("id"))
    counts = {row["status"]: row["total"] for row in rows}
    active_count = counts.get("Active", 0)
    past_due_count = counts.get("Past Due", 0)
    total_count = active_count + past_due_count
    ver_suffix = f" (v{ctx.slot_version})" if ctx.slot_version >= 2 else ""
    return [
        {
            "title": f"Total Subscribers{ver_suffix}",
            "value": str(total_count),
            "subtitle": "Queried live via ORM Count()",
        },
        {"title": "Active Plans", "value": str(active_count), "color": "#16a34a"},
        {"title": "Past Due", "value": str(past_due_count), "color": "#dc2626"},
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
