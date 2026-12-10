"""Billing UI contributions."""

from __future__ import annotations

import django

from crm_core.contracts import DashboardCard
from djslots import (
    Action,
    DataItem,
    DataProviderContribution,
    MenuItem,
    SlotContext,
    TemplateContribution,
    contribute,
)

ROW_PAY_TEMPLATE = (
    "billing/partials/slots.html#row_pay_btn"
    if django.VERSION >= (6, 0)
    else "billing/partials/row_pay_btn.html"
)


def billing_subscriber_cards(ctx: SlotContext) -> list[DataItem]:
    return [
        DataItem(
            key="monthly-recurring-revenue",
            value=DashboardCard(
                "Monthly recurring", "$4,250", "Across active plans", "currency", "violet"
            ),
        )
    ]


contribute(
    MenuItem(
        id="billing.nav_invoices",
        slot="crm.nav.main",
        label="Billing & Invoices",
        url_name="billing:invoices",
        icon="credit-card",
        weight=110,
    )
)
contribute(
    TemplateContribution(
        id="billing.customer_balance",
        slot="crm.customer.detail.sidebar",
        template="billing/balance_panel.html",
        weight=100,
        context_fn=lambda ctx: {
            "balance": "$149.00" if ctx["object"].status == "Past Due" else "$0.00",
            "past_due": ctx["object"].status == "Past Due",
        },
    )
)
contribute(
    Action(
        id="billing.create_invoice",
        slot="crm.customer.detail.actions",
        label="Preview invoices",
        url_name="billing:invoices",
        weight=100,
    )
)
contribute(
    Action(
        id="billing.reconcile",
        slot="crm.customer.detail.actions",
        label="Run reconciliation",
        url_name="billing:reconcile",
        method="post",
        weight=110,
    )
)
contribute(
    Action(
        id="billing.row_invoices",
        slot="crm.customer.list.row_actions",
        label="Invoices",
        url_name="billing:invoices",
        weight=100,
    )
)
contribute(
    Action(
        id="billing.row_past_due_review",
        slot="crm.customer.list.row_actions",
        label="Past-due review",
        url_name="billing:invoices",
        weight=110,
        visible=lambda ctx: ctx["object"].status == "Past Due",
    )
)
contribute(
    DataProviderContribution(
        id="billing.subscriber_cards",
        slot="crm.dashboard.subscriber_cards",
        provide=billing_subscriber_cards,
        weight=20,
    )
)
contribute(
    TemplateContribution(
        id="billing.row_pay_btn",
        slot="crm.customer.list.inline_actions",
        template=ROW_PAY_TEMPLATE,
        weight=10,
    )
)
