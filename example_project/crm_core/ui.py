"""Core navigation contributions for crm_core."""

from __future__ import annotations

from djslots import MenuItem, TemplateContribution, contribute

contribute(
    MenuItem(
        id="crm_core.nav_dashboard",
        slot="crm.nav.main",
        label="Dashboard",
        url_name="crm_core:dashboard",
        icon="home",
        weight=10,
    )
)
contribute(
    MenuItem(
        id="crm_core.nav_customers",
        slot="crm.nav.main",
        label="Customers",
        url_name="crm_core:customer_list",
        icon="users",
        weight=20,
    )
)
contribute(
    TemplateContribution(
        id="crm_core.sub_card_total",
        slot="crm.dashboard.subscriber_cards",
        template="crm_core/partials/subscriber_cards.html#card_total",
        weight=10,
    )
)
contribute(
    TemplateContribution(
        id="crm_core.sub_card_active",
        slot="crm.dashboard.subscriber_cards",
        template="crm_core/partials/subscriber_cards.html#card_active",
        weight=20,
    )
)
contribute(
    TemplateContribution(
        id="crm_core.sub_card_past_due",
        slot="crm.dashboard.subscriber_cards",
        template="crm_core/partials/subscriber_cards.html#card_past_due",
        weight=30,
    )
)
