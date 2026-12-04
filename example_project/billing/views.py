"""Billing views."""

from __future__ import annotations

from django.http import HttpRequest, HttpResponse
from django.shortcuts import render


def invoice_list(request: HttpRequest) -> HttpResponse:
    return render(request, "billing/invoices.html", {"page_title": "Billing & Invoices"})
