"""Billing UI contributions with ORM queries, permissions, and model/predicate gating."""

from __future__ import annotations

from django.db.models import Sum
from django.urls import reverse

from billing.models import Invoice
from djslots import Contribution, SlotContext, contribute


def _customer_balance_ctx(ctx: SlotContext) -> dict[str, object]:
    customer = ctx["object"]
    unpaid_cents = (
        Invoice.objects.filter(customer=customer, is_paid=False).aggregate(
            total=Sum("amount_cents")
        )["total"]
        or 0
    )
    return {
        "balance": f"${unpaid_cents / 100:,.2f}",
        "past_due": unpaid_cents > 0,
    }


def _past_due_badge_ctx(ctx: SlotContext) -> dict[str, object]:
    customer = ctx["object"]
    unpaid_cents = (
        Invoice.objects.filter(customer=customer, is_paid=False).aggregate(
            total=Sum("amount_cents")
        )["total"]
        or 0
    )
    return {"label": f"Past Due (${unpaid_cents / 100:,.2f})"}


def _mrr_ctx(_ctx: SlotContext) -> dict[str, object]:
    paid_cents = (
        Invoice.objects.filter(is_paid=True).aggregate(total=Sum("amount_cents"))["total"] or 0
    )
    return {"title": "Monthly Recurring", "value": f"${paid_cents / 100:,.0f}"}


contribute(
    Contribution(
        id="billing.nav_invoices",
        slot="crm.nav.main",
        permissions=("billing.view_invoice",),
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
        permissions=("billing.view_invoice",),
        models=("crm_core.customer",),
        weight=100,
        context_fn=_customer_balance_ctx,
    )
)
contribute(
    Contribution(
        id="billing.past_due_badge",
        slot="crm.customer.header.badges",
        permissions=("billing.view_invoice",),
        models=("crm_core.customer",),
        visible=lambda ctx: getattr(ctx["object"], "status", "") == "Past Due",
        context_fn=_past_due_badge_ctx,
        weight=10,
    )
)
contribute(
    Contribution(
        id="billing.create_invoice",
        slot="crm.customer.detail.actions",
        permissions=("billing.add_invoice",),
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
        permissions=("billing.view_invoice",),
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
        permissions=("billing.view_invoice",),
        context_fn=_mrr_ctx,
        version=2,
        weight=25,
    )
)
contribute(
    Contribution(
        id="billing.row_pay_btn",
        slot="crm.customer.list.inline_actions",
        template="billing/partials/slots.html#row_pay_btn",
        permissions=("billing.view_invoice",),
        models=("crm_core.customer",),
        # Zero-query visibility check using prefetched unpaid_invoices from customer_list view
        visible=lambda ctx: bool(getattr(ctx["object"], "unpaid_invoices", [])),
        weight=10,
    )
)
