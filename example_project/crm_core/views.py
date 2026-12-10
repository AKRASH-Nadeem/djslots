"""Views for crm_core."""

from __future__ import annotations

from dataclasses import dataclass

import django
from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import render


@dataclass(frozen=True)
class Customer:
    pk: int
    name: str
    plan: str
    status: str


CUSTOMERS = {
    1: Customer(pk=1, name="Acme Fiber Co.", plan="10G Business", status="Active"),
    2: Customer(pk=2, name="Northside Clinic", plan="1G Dedicated", status="Active"),
    3: Customer(pk=3, name="Harbor Cafe", plan="500M Pro", status="Past Due"),
}


def dashboard(request: HttpRequest) -> HttpResponse:
    return render(
        request,
        "crm_core/dashboard.html",
        {
            "page_title": "ISP CRM Dashboard",
            "customer_count": len(CUSTOMERS),
            "active_customer_count": sum(c.status == "Active" for c in CUSTOMERS.values()),
            "show_ticket_metrics": request.GET.get("ticket_metrics", "1") == "1",
        },
    )


def dashboard_summary(request: HttpRequest) -> HttpResponse:
    context = {"page_title": "Dashboard summary", "customer_count": len(CUSTOMERS)}
    is_fragment_request = request.headers.get("HX-Request") == "true"
    if is_fragment_request and django.VERSION >= (6, 0):
        return render(
            request,
            "crm_core/partials/dashboard_summary.html#dashboard_summary",
            context,
        )
    if is_fragment_request:
        return render(request, "crm_core/partials/dashboard_summary_fallback.html", context)
    return render(request, "crm_core/dashboard_summary_page.html", context)


def customer_list(request: HttpRequest) -> HttpResponse:
    return render(
        request,
        "crm_core/customer_list.html",
        {"page_title": "Customers", "customers": list(CUSTOMERS.values())},
    )


def customer_detail(request: HttpRequest, pk: int) -> HttpResponse:
    customer = CUSTOMERS.get(pk)
    if customer is None:
        raise Http404("Customer not found")
    return render(
        request,
        "crm_core/customer_detail.html",
        {"page_title": customer.name, "customer": customer},
    )
