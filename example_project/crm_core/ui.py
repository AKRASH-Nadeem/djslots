"""Core navigation contributions for crm_core."""

from __future__ import annotations

from crm_core.contracts import DashboardCard
from djslots import DataItem, DataProviderContribution, MenuItem, SlotContext, contribute


def core_subscriber_cards(ctx: SlotContext) -> list[DataItem]:
    count = int(ctx.get("customer_count", 0))
    active = int(ctx.get("active_customer_count", 0))
    return [
        DataItem(
            key="total-subscribers",
            weight=10,
            value=DashboardCard("Subscribers", str(count), "All customer accounts", "users"),
        ),
        DataItem(
            key="active-subscribers",
            weight=20,
            value=DashboardCard(
                "Active", str(active), "Accounts in good standing", "check", "green"
            ),
        ),
    ]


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
    DataProviderContribution(
        id="crm_core.subscriber_cards",
        slot="crm.dashboard.subscriber_cards",
        provide=core_subscriber_cards,
        weight=10,
    )
)
