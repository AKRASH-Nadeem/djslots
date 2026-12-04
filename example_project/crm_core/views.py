"""Views for crm_core."""

from __future__ import annotations

from dataclasses import dataclass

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
        {"page_title": "ISP CRM Dashboard", "customer_count": len(CUSTOMERS)},
    )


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
