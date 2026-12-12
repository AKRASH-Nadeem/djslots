"""Tickets UI contributions: ORM queries, HTMX lazy panels, django-rules, and feature gating."""

from __future__ import annotations

import django
from django.urls import reverse

from djslots import Contribution, SlotContext, contribute
from tickets.forms import QuickTicketForm
from tickets.models import SupportTicket


def _tpl(partial_name: str, fallback: str) -> str:
    return f"tickets/partials/slots.html#{partial_name}" if django.VERSION >= (6, 0) else fallback


def _tickets_nav_open(ctx: SlotContext) -> dict[str, object]:
    open_url = reverse("tickets:open")
    return {
        "label": "Open Tickets",
        "url": open_url,
        "group": "Support",
        "active": ctx.request.path == open_url,
        "rank": 200,
        "rank_b": 20,
    }


def _tickets_nav_sla(ctx: SlotContext) -> dict[str, object]:
    sla_url = reverse("tickets:sla")
    return {
        "label": "SLA Breaches",
        "url": sla_url,
        "active": ctx.request.path == sla_url,
        "rank": 210,
        "rank_b": 30,
    }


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
        template="tickets/partials/customer_panel_lazy.html",
        permissions=("tickets.view_supportticket",),
        models=("crm_core.customer",),
        context_fn=lambda ctx: {
            "dom_id": f"tickets-lazy-panel-{ctx['object'].pk}",
            "panel_url": reverse("tickets:customer_panel", args=[ctx["object"].pk]),
        },
        weight=200,
    )
)
contribute(
    Contribution(
        id="tickets.quick_ticket_form",
        slot="crm.customer.detail.sidebar",
        template="tickets/partials/quick_ticket_form.html",
        permissions=("tickets.add_supportticket",),
        models=("crm_core.customer",),
        context_fn=lambda ctx: {
            "form": QuickTicketForm(),
            "action_url": reverse("tickets:quick_create", args=[ctx["object"].pk]),
        },
        weight=210,
    )
)
contribute(
    Contribution(
        id="tickets.quick_escalate_hx",
        slot="crm.customer.detail.hx_actions",
        permissions=("crm_core.escalate_customer",),
        models=("crm_core.customer",),
        visible=lambda ctx: ctx.request.user.has_perm("crm_core.escalate_customer", ctx["object"]),
        context_fn=lambda ctx: {
            "label": "Quick Escalate (HTMX + Rules)",
            "url": reverse("tickets:quick_escalate", args=[ctx["object"].pk]),
            "method": "post",
            "target": "#toast-region",
            "swap": "beforeend",
            "vals": {"source": "detail_hx_bar"},
            "style": "background:#b91c1c;",
        },
        weight=20,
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
        template=_tpl("dropdown_new_ticket", "tickets/partials/dropdown_new_ticket.html"),
        permissions=("tickets.add_supportticket",),
        weight=10,
    )
)
contribute(
    Contribution(
        id="tickets.row_ticket_btn",
        slot="crm.customer.list.inline_actions",
        template=_tpl("row_ticket_btn", "tickets/partials/row_ticket_btn.html"),
        permissions=("tickets.add_supportticket",),
        weight=20,
    )
)
