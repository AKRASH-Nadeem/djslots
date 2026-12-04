"""Tickets UI contributions."""

from __future__ import annotations

from djslots import MenuGroup, MenuItem, TemplateContribution, contribute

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
    TemplateContribution(
        id="tickets.dashboard_widget",
        slot="crm.dashboard.widgets",
        template="tickets/dashboard_widget.html",
        weight=200,
    )
)
