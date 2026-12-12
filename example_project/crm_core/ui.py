"""Core navigation, banners, assets, and dashboard KPI contributions for crm_core."""

from __future__ import annotations

from django.contrib.messages import get_messages
from django.db.models import Count
from django.urls import reverse

from crm_core.models import Customer
from djslots import Contribution, SlotContext, contribute


def _nav_items(ctx: SlotContext) -> list[dict[str, object]]:
    path = ctx.request.path
    dash_url = reverse("crm_core:dashboard")
    cust_url = reverse("crm_core:customer_list")
    return [
        {
            "label": "Dashboard",
            "url": dash_url,
            "active": path == dash_url,
            "rank": 10,
            "rank_b": 10,
        },
        {
            "label": "Customers",
            "url": cust_url,
            "active": path.startswith(cust_url),
            "rank": 20,
            "rank_b": 40,
        },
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
        version=">=1, <=3",
        allow_experimental=True,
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
contribute(
    Contribution(
        id="crm_core.messages_banner",
        slot="crm.page.banners",
        template="crm_core/partials/messages_banner.html",
        visible=lambda ctx: bool(get_messages(ctx.request)),
        weight=5,
    )
)
contribute(
    Contribution(
        id="crm_core.promo_banner",
        slot="crm.page.banners",
        feature="constance:SHOW_PROMO_BANNER",
        context_fn=lambda _ctx: {
            "title": "Constance Banner",
            "message": "Fiber 10G upgrade promotion active (controlled by django-constance).",
            "bg": "#eff6ff",
            "border": "#93c5fd",
            "color": "#1e3a8a",
        },
        weight=10,
    )
)
contribute(
    Contribution(
        id="crm_core.maintenance_banner",
        slot="crm.page.banners",
        feature="flags:MAINTENANCE_BANNER",
        context_fn=lambda _ctx: {
            "title": "Scheduled Maintenance",
            "message": "Core router maintenance window active (django-flags ?maint_banner=1).",
            "bg": "#fef3c7",
            "border": "#fcd34d",
            "color": "#92400e",
        },
        weight=20,
    )
)
contribute(
    Contribution(
        id="crm_core.alpine_app_js",
        slot="crm.page.assets",
        context_fn=lambda _ctx: [{"kind": "js", "path": "crm_core/js/app.js"}],
        weight=10,
    )
)
