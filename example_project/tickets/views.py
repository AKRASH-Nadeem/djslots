"""Tickets views."""

from __future__ import annotations

from django.http import HttpRequest, HttpResponse
from django.shortcuts import render


def open_tickets(request: HttpRequest) -> HttpResponse:
    return render(request, "tickets/list.html", {"page_title": "Open Tickets", "filter": "open"})


def sla_breaches(request: HttpRequest) -> HttpResponse:
    return render(request, "tickets/list.html", {"page_title": "SLA Breaches", "filter": "sla"})
