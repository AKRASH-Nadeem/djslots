"""Core navigation contributions for crm_core."""

from __future__ import annotations

from djslots import MenuItem, contribute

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
