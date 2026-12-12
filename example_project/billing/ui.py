"""Billing UI contributions: ORM queries, HTMX actions, Alpine, A/B, v3 canary, guardian."""

from __future__ import annotations

import django
from django.db.models import Sum
from django.urls import reverse

from billing.models import Invoice
from crm_core.integrations import in_variant, obj_perm
from djslots import Contribution, SlotContext, contribute


def _tpl(partial_name: str, fallback: str) -> str:
    return f"billing/partials/slots.html#{partial_name}" if django.VERSION >= (6, 0) else fallback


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


def _alpine_breakdown_ctx(ctx: SlotContext) -> dict[str, object]:
    customer = ctx["object"]
    invoices = list(Invoice.objects.filter(customer=customer).order_by("number"))
    total_cents = sum(inv.amount_cents for inv in invoices)
    return {
        "dom_id": f"billing-breakdown-{customer.pk}",
        "breakdown": {
            "items": [
                {
                    "number": inv.number,
                    "amount": f"${inv.amount_cents / 100:,.2f}",
                    "status": "Paid" if inv.is_paid else "Unpaid",
                }
                for inv in invoices
            ],
            "total": f"${total_cents / 100:,.2f}",
        },
    }


contribute(
    Contribution(
        id="billing.nav_invoices",
        slot="crm.nav.main",
        permissions=("billing.view_invoice",),
        context_fn=lambda ctx: {
            "label": "Billing & Invoices",
            "url": reverse("billing:invoices"),
            "active": ctx.request.path == reverse("billing:invoices"),
            "rank": 110,
            "rank_b": 15,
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
        id="billing.alpine_breakdown",
        slot="crm.customer.detail.sidebar",
        template="billing/partials/alpine_breakdown.html",
        permissions=("billing.view_invoice",),
        models=("crm_core.customer",),
        weight=120,
        context_fn=_alpine_breakdown_ctx,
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
        id="billing.send_reminder_hx",
        slot="crm.customer.detail.hx_actions",
        permissions=("billing.change_invoice",),
        models=("crm_core.customer",),
        visible=lambda ctx: getattr(ctx["object"], "status", "") == "Past Due",
        context_fn=lambda ctx: {
            "label": "Send Reminder (HTMX)",
            "url": reverse("billing:send_reminder", args=[ctx["object"].pk]),
            "method": "post",
            "target": "#toast-region",
            "swap": "beforeend",
            "vals": {"channel": "email"},
            "style": "background:#0369a1;",
        },
        weight=10,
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
        id="billing.row_guardian_edit",
        slot="crm.customer.list.row_actions",
        models=("crm_core.customer",),
        visible=obj_perm("crm_core.change_customer"),
        context_fn=lambda ctx: {
            "label": "VIP Edit (Guardian)",
            "url": reverse("crm_core:customer_detail", args=[ctx["object"].pk]),
        },
        weight=120,
    )
)
contribute(
    Contribution(
        id="billing.subscriber_mrr_card",
        slot="crm.dashboard.subscriber_cards",
        template=_tpl("subscriber_mrr_card", "billing/partials/subscriber_mrr_card.html"),
        permissions=("billing.view_invoice",),
        context_fn=_mrr_ctx,
        version=">=2, <=3",
        allow_experimental=True,
        weight=25,
    )
)
contribute(
    Contribution(
        id="billing.mrr_trend_v3",
        slot="crm.dashboard.subscriber_cards",
        template="billing/partials/mrr_trend_v3.html",
        feature="waffle:billing_mrr_trend",
        permissions=("billing.view_invoice",),
        context_fn=lambda _ctx: {
            "title": "MRR Growth (v3 Canary)",
            "value": "+14.2%",
            "subtitle": "v3 contract + waffle:billing_mrr_trend",
        },
        version=3,
        allow_experimental=True,
        weight=35,
    )
)
contribute(
    Contribution(
        id="billing.upsell_control",
        slot="crm.dashboard.widgets",
        template="billing/partials/upsell_card.html",
        permissions=("billing.view_invoice",),
        visible=in_variant("dashboard_upsell", "control"),
        context_fn=lambda _ctx: {
            "heading": "Auto-Pay Adoption",
            "copy": "Enable auto-pay reminders for Past Due accounts.",
            "variant": "control",
            "border_color": "#cbd5e1",
            "bg_color": "#ffffff",
        },
        weight=150,
    )
)
contribute(
    Contribution(
        id="billing.upsell_test",
        slot="crm.dashboard.widgets",
        template="billing/partials/upsell_card.html",
        permissions=("billing.view_invoice",),
        visible=in_variant("dashboard_upsell", "test"),
        context_fn=lambda _ctx: {
            "heading": "Boost Collections +22%",
            "copy": "Turn on 1-click ACH auto-pay & SMS dunning now.",
            "variant": "test",
            "border_color": "#0284c7",
            "bg_color": "#f0f9ff",
        },
        weight=150,
    )
)
contribute(
    Contribution(
        id="billing.row_pay_btn",
        slot="crm.customer.list.inline_actions",
        template=_tpl("row_pay_btn", "billing/partials/row_pay_btn.html"),
        permissions=("billing.view_invoice",),
        models=("crm_core.customer",),
        # Zero-query visibility check using prefetched unpaid_invoices from customer_list view
        visible=lambda ctx: bool(getattr(ctx["object"], "unpaid_invoices", [])),
        weight=10,
    )
)
