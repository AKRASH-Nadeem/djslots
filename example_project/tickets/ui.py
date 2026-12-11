"""Tickets UI contributions with ORM queries, permissions, and feature-flag gating."""

from __future__ import annotations

from django.urls import reverse

from djslots import Contribution, SlotContext, contribute
from tickets.models import SupportTicket


def _tickets_nav_open(ctx: SlotContext) -> dict[str, object]:
    open_url = reverse("tickets:open")
    return {
        "label": "Open Tickets",
        "url": open_url,
        "group": "Support",
        "active": ctx.request.path == open_url,
    }


def _tickets_nav_sla(ctx: SlotContext) -> dict[str, object]:
    sla_url = reverse("tickets:sla")
    return {
        "label": "SLA Breaches",
        "url": sla_url,
        "active": ctx.request.path == sla_url,
    }


def _customer_tickets_ctx(ctx: SlotContext) -> dict[str, object]:
    customer = ctx["object"]
    open_tickets = list(SupportTicket.objects.filter(customer=customer, is_open=True)[:5])
    return {"customer": customer, "tickets": open_tickets}


def _activity_events_ctx(_ctx: SlotContext) -> list[dict[str, object]]:
    qs = SupportTicket.objects.select_related("customer").filter(is_open=True)[:3]
    return [
        {
            "actor": t.customer.name,
            "summary": t.subject,
            "time": "SLA Breached" if t.sla_breached else t.priority,
        }
        for t in qs
    ]


def _sla_alerts_ctx(_ctx: SlotContext) -> list[dict[str, object]]:
    breaches = SupportTicket.objects.select_related("customer").filter(
        is_open=True, sla_breached=True
    )
    return [
        {
            "title": f"SLA Breach: {t.customer.name}",
            "detail": f"{t.subject} (Priority: {t.priority})",
        }
        for t in breaches
    ]


contribute(
    Contribution(
        id="tickets.nav_open",
        slot="crm.nav.main",
        permissions=("tickets.view_supportticket",),
        context_fn=_tickets_nav_open,
        weight=200,
    )
)
contribute(
    Contribution(
        id="tickets.nav_sla",
        slot="crm.nav.main",
        permissions=("tickets.view_supportticket",),
        feature="sla_monitoring",
        context_fn=_tickets_nav_sla,
        weight=210,
    )
)
contribute(
    Contribution(
        id="tickets.customer_panel",
        slot="crm.customer.detail.sidebar",
        template="tickets/customer_panel.html",
        permissions=("tickets.view_supportticket",),
        models=("crm_core.customer",),
        context_fn=_customer_tickets_ctx,
        weight=200,
    )
)
contribute(
    Contribution(
        id="tickets.dashboard_widget",
        slot="crm.dashboard.widgets",
        template="tickets/dashboard_widget.html",
        permissions=("tickets.view_supportticket",),
        context_fn=lambda _ctx: {"open_count": SupportTicket.objects.filter(is_open=True).count()},
        weight=200,
    )
)
contribute(
    Contribution(
        id="tickets.activity_events",
        slot="crm.dashboard.activity_feed",
        permissions=("tickets.view_supportticket",),
        allow_experimental=True,
        context_fn=_activity_events_ctx,
        weight=10,
    )
)
contribute(
    Contribution(
        id="tickets.sla_alerts",
        slot="crm.dashboard.alerts",
        permissions=("tickets.view_supportticket",),
        feature="sla_monitoring",
        context_fn=_sla_alerts_ctx,
        weight=10,
    )
)
contribute(
    Contribution(
        id="tickets.dropdown_new_ticket",
        slot="crm.customer.detail.dropdown_actions",
        template="tickets/partials/slots.html#dropdown_new_ticket",
        permissions=("tickets.add_supportticket",),
        weight=10,
    )
)
contribute(
    Contribution(
        id="tickets.row_ticket_btn",
        slot="crm.customer.list.inline_actions",
        template="tickets/partials/slots.html#row_ticket_btn",
        permissions=("tickets.add_supportticket",),
        weight=20,
    )
)
