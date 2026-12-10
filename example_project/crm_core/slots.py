"""Slot declarations for the ISP CRM host."""

from __future__ import annotations

from crm_core.contracts import DashboardCard
from djslots import (
    Action,
    CallableContribution,
    DataProviderContribution,
    MenuGroup,
    MenuItem,
    SlotSpec,
    Stability,
    TemplateContribution,
    declare,
)

declare(
    SlotSpec(
        name="crm.nav.main",
        description="Primary sidebar navigation menu.",
        kinds=frozenset({MenuItem, MenuGroup}),
        stability=Stability.STABLE,
        since="0.1",
    )
)
declare(
    SlotSpec(
        name="crm.page.header.actions",
        description="Top-right page header action buttons.",
        kinds=frozenset({Action}),
        stability=Stability.STABLE,
        since="0.1",
    )
)
declare(
    SlotSpec(
        name="crm.customer.detail.sidebar",
        description="Panels displayed in the customer detail sidebar.",
        kinds=frozenset({TemplateContribution, CallableContribution}),
        context={"object": object},
        stability=Stability.STABLE,
        since="0.1",
    )
)
declare(
    SlotSpec(
        name="crm.customer.detail.actions",
        description="Per-customer action buttons on the customer detail page.",
        kinds=frozenset({Action}),
        context={"object": object},
        stability=Stability.STABLE,
        since="0.1",
    )
)
declare(
    SlotSpec(
        name="crm.customer.list.row_actions",
        description="Row-level actions in the customer table (data-only).",
        kinds=frozenset({Action}),
        context={"object": object},
        stability=Stability.STABLE,
        since="0.1",
    )
)
declare(
    SlotSpec(
        name="crm.dashboard.widgets",
        description="Dashboard summary cards.",
        kinds=frozenset({TemplateContribution}),
        stability=Stability.STABLE,
        since="0.1",
    )
)
declare(
    SlotSpec(
        name="crm.dashboard.subscriber_cards",
        description="Subscriber overview cards contributed as typed data and rendered by the host.",
        kinds=frozenset({DataProviderContribution}),
        data_type=DashboardCard,
        stability=Stability.STABLE,
        since="0.1",
    )
)
declare(
    SlotSpec(
        name="crm.customer.header.badges",
        description="Status badges next to the customer name in the detail header.",
        kinds=frozenset({TemplateContribution}),
        context={"object": object},
        placeholder="crm_core/partials/badge_placeholder.html",
        stability=Stability.STABLE,
        since="0.1",
    )
)
declare(
    SlotSpec(
        name="crm.customer.detail.dropdown_actions",
        description="Dropdown menu items inside the customer 'More' menu.",
        kinds=frozenset({TemplateContribution}),
        context={"object": object},
        stability=Stability.STABLE,
        since="0.1",
    )
)
declare(
    SlotSpec(
        name="crm.customer.list.inline_actions",
        description="Compact inline icon action buttons in the customer table row.",
        kinds=frozenset({TemplateContribution}),
        context={"object": object},
        stability=Stability.STABLE,
        since="0.1",
    )
)
