"""Billing views, including HTMX action endpoint with HX-Trigger."""

from __future__ import annotations

from django.contrib.auth.decorators import permission_required
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_POST
from django.views.decorators.vary import vary_on_headers
from django_htmx.http import trigger_client_event

from crm_core.models import Customer


def invoice_list(request: HttpRequest) -> HttpResponse:
    return render(request, "billing/invoices.html", {"page_title": "Billing & Invoices"})


@require_POST
@permission_required("billing.change_invoice", raise_exception=True)
@vary_on_headers("HX-Request")
def send_reminder(request: HttpRequest, pk: int) -> HttpResponse:
    """HTMX POST endpoint: sends toast, OOB status, and triggers sidebar refresh."""
    customer = get_object_or_404(Customer, pk=pk)
    channel = request.POST.get("channel", "email")
    resp = render(
        request,
        "billing/partials/toast.html",
        {
            "customer": customer,
            "channel": channel,
            "message": f"Payment reminder queued for {customer.name} via {channel}.",
        },
    )
    return trigger_client_event(resp, "customer-sidebar-refresh", {"customer_id": customer.pk})
