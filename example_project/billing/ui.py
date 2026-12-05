"""Billing UI contributions."""

from __future__ import annotations

from djslots import Action, MenuItem, TemplateContribution, contribute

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
        label="Create Invoice",
        url_name="billing:invoices",
        weight=100,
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
    TemplateContribution(
        id="billing.subscriber_mrr_card",
        slot="crm.dashboard.subscriber_cards",
        template="billing/partials/slots.html#subscriber_mrr_card",
        weight=25,
    )
)
contribute(
    TemplateContribution(
        id="billing.row_pay_btn",
        slot="crm.customer.list.inline_actions",
        template="billing/partials/slots.html#row_pay_btn",
        weight=10,
    )
)
