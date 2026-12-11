"""Tickets UI contributions."""

from __future__ import annotations

from django.urls import reverse

from djslots import Contribution, SlotContext, contribute


def _tickets_nav(ctx: SlotContext) -> list[dict[str, object]]:
    path = ctx.request.path
    open_url = reverse("tickets:open")
    sla_url = reverse("tickets:sla")
    return [
        {
            "label": "Open Tickets",
            "url": open_url,
            "group": "Support",
            "active": path == open_url,
        },
        {
            "label": "SLA Breaches",
            "url": sla_url,
            "active": path == sla_url,
        },
    ]


contribute(
    Contribution(
        id="tickets.nav_items",
        slot="crm.nav.main",
        context_fn=_tickets_nav,
        weight=200,
    )
)
contribute(
    Contribution(
        id="tickets.customer_panel",
        slot="crm.customer.detail.sidebar",
        template="tickets/customer_panel.html",
        context_fn=lambda ctx: {"customer": ctx["object"]},
        weight=200,
    )
)
contribute(
    Contribution(
        id="tickets.dashboard_widget",
        slot="crm.dashboard.widgets",
        template="tickets/dashboard_widget.html",
        weight=200,
    )
)
contribute(
    Contribution(
        id="tickets.activity_events",
        slot="crm.dashboard.activity_feed",
        allow_experimental=True,
        context_fn=lambda _ctx: [
            {"actor": "NOC Bot", "summary": "Resolved fiber splice ticket #412", "time": "2m ago"},
            {
                "actor": "Alice",
                "summary": "Escalated SLA breach for Acme Fiber Co.",
                "time": "14m ago",
            },
        ],
        weight=10,
    )
)
contribute(
    Contribution(
        id="tickets.dropdown_new_ticket",
        slot="crm.customer.detail.dropdown_actions",
        template="tickets/partials/slots.html#dropdown_new_ticket",
        weight=10,
    )
)
contribute(
    Contribution(
        id="tickets.row_ticket_btn",
        slot="crm.customer.list.inline_actions",
        template="tickets/partials/slots.html#row_ticket_btn",
        weight=20,
    )
)
