"""Billing UI contributions."""

from __future__ import annotations

from django.urls import reverse

from djslots import Contribution, contribute

contribute(
    Contribution(
        id="billing.nav_invoices",
        slot="crm.nav.main",
        context_fn=lambda ctx: {
            "label": "Billing & Invoices",
            "url": reverse("billing:invoices"),
            "active": ctx.request.path == reverse("billing:invoices"),
        },
        weight=110,
    )
)
contribute(
    Contribution(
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
    Contribution(
        id="billing.create_invoice",
        slot="crm.customer.detail.actions",
        context_fn=lambda _ctx: {
            "label": "Create Invoice",
            "url": reverse("billing:invoices"),
        },
        weight=100,
    )
)
contribute(
    Contribution(
        id="billing.row_invoices",
        slot="crm.customer.list.row_actions",
        context_fn=lambda _ctx: {
            "label": "Invoices",
            "url": reverse("billing:invoices"),
        },
        weight=100,
    )
)
contribute(
    Contribution(
        id="billing.subscriber_mrr_card",
        slot="crm.dashboard.subscriber_cards",
        template="billing/partials/slots.html#subscriber_mrr_card",
        context_fn=lambda _ctx: {"title": "Monthly Recurring Revenue", "value": "$48,200"},
        version=2,
        weight=25,
    )
)
contribute(
    Contribution(
        id="billing.row_pay_btn",
        slot="crm.customer.list.inline_actions",
        template="billing/partials/slots.html#row_pay_btn",
        weight=10,
    )
)
