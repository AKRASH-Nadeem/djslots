"""Billing views."""

from __future__ import annotations

from django.http import HttpRequest, HttpResponse
from django.shortcuts import render
from django.views.decorators.http import require_POST


def invoice_list(request: HttpRequest) -> HttpResponse:
    return render(request, "billing/invoices.html", {"page_title": "Billing & Invoices"})


@require_POST
def reconcile(request: HttpRequest) -> HttpResponse:
    return HttpResponse("Reconciliation queued. This example endpoint requires POST.")
