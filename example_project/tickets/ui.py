"""Tickets UI contributions."""

from __future__ import annotations

import django

from crm_core.contracts import DashboardCard
from djslots import (
    DataItem,
    DataProviderContribution,
    MenuGroup,
    MenuItem,
    SlotContext,
    TemplateContribution,
    contribute,
)

DROPDOWN_TICKET_TEMPLATE = (
    "tickets/partials/slots.html#dropdown_new_ticket"
    if django.VERSION >= (6, 0)
    else "tickets/partials/dropdown_new_ticket.html"
)
ROW_TICKET_TEMPLATE = (
    "tickets/partials/slots.html#row_ticket_btn"
    if django.VERSION >= (6, 0)
    else "tickets/partials/row_ticket_btn.html"
)


def ticket_subscriber_cards(ctx: SlotContext) -> list[DataItem]:
    if not ctx.get("show_ticket_metrics", True):
        return []
    return [
        DataItem(
            key="open-tickets",
            value=DashboardCard("Open tickets", "8", "Across all customers", "life-buoy", "amber"),
        ),
        DataItem(
            key="sla-breaches",
            value=DashboardCard("SLA breaches", "2", "Need attention", "alert", "red"),
        ),
    ]


contribute(
    MenuGroup(
        id="tickets.nav_group",
        slot="crm.nav.main",
        label="Support",
        slug="support",
        icon="life-buoy",
        weight=200,
    )
)
contribute(
    MenuItem(
        id="tickets.nav_open",
        slot="crm.nav.main",
        label="Open Tickets",
        url_name="tickets:open",
        group="support",
        weight=10,
    )
)
contribute(
    MenuItem(
        id="tickets.nav_sla",
        slot="crm.nav.main",
        label="SLA Breaches",
        url_name="tickets:sla",
        group="support",
        weight=20,
    )
)
contribute(
    TemplateContribution(
        id="tickets.customer_panel",
        slot="crm.customer.detail.sidebar",
        template="tickets/customer_panel.html",
        context_fn=lambda ctx: {"customer": ctx["object"]},
        weight=200,
    )
)
contribute(
    DataProviderContribution(
        id="tickets.subscriber_cards",
        slot="crm.dashboard.subscriber_cards",
        provide=ticket_subscriber_cards,
        weight=30,
        feature="ticket_metrics",
    )
)
contribute(
    TemplateContribution(
        id="tickets.dashboard_widget",
        slot="crm.dashboard.widgets",
        template="tickets/dashboard_widget.html",
        weight=200,
    )
)
contribute(
    TemplateContribution(
        id="tickets.dropdown_new_ticket",
        slot="crm.customer.detail.dropdown_actions",
        template=DROPDOWN_TICKET_TEMPLATE,
        weight=10,
    )
)
contribute(
    TemplateContribution(
        id="tickets.row_ticket_btn",
        slot="crm.customer.list.inline_actions",
        template=ROW_TICKET_TEMPLATE,
        weight=20,
    )
)
