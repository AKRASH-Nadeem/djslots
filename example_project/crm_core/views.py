"""Views for crm_core."""

from __future__ import annotations

from django.db.models import Prefetch
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, render

from billing.models import Invoice
from crm_core.models import Customer, EquipmentNote


def dashboard(request: HttpRequest) -> HttpResponse:
    return render(
        request,
        "crm_core/dashboard.html",
        {
            "page_title": "ISP CRM Dashboard",
            "customer_count": Customer.objects.count(),
        },
    )


def customer_list(request: HttpRequest) -> HttpResponse:
    customers = Customer.objects.prefetch_related(
        Prefetch(
            "invoices",
            queryset=Invoice.objects.filter(is_paid=False),
            to_attr="unpaid_invoices",
        )
    )
    return render(
        request,
        "crm_core/customer_list.html",
        {"page_title": "Customers", "customers": customers},
    )


def customer_detail(request: HttpRequest, pk: int) -> HttpResponse:
    customer = get_object_or_404(Customer, pk=pk)
    equipment_note = EquipmentNote.objects.filter(customer=customer).first()
    return render(
        request,
        "crm_core/customer_detail.html",
        {
            "page_title": customer.name,
            "customer": customer,
            "equipment_note": equipment_note,
        },
    )


def htmx_activity_feed(request: HttpRequest) -> HttpResponse:
    """HTMX partial endpoint demonstrating HX-Request overlay script suppression."""
    return render(request, "crm_core/partials/htmx_activity_fragment.html")
