"""Tickets views, including HTMX lazy panel and django-rules-protected escalation."""

from __future__ import annotations

from django.contrib import messages
from django.contrib.auth.decorators import permission_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from django.views.decorators.vary import vary_on_headers
from django_htmx.http import trigger_client_event

from crm_core.models import Customer
from tickets.forms import QuickTicketForm
from tickets.models import SupportTicket


def open_tickets(request: HttpRequest) -> HttpResponse:
    return render(request, "tickets/list.html", {"page_title": "Open Tickets", "filter": "open"})


def sla_breaches(request: HttpRequest) -> HttpResponse:
    return render(request, "tickets/list.html", {"page_title": "SLA Breaches", "filter": "sla"})


@permission_required("tickets.view_supportticket", raise_exception=True)
@vary_on_headers("HX-Request")
def customer_panel_partial(request: HttpRequest, pk: int) -> HttpResponse:
    """HTMX lazy-loaded panel for a customer's open tickets with Paginator."""
    customer = get_object_or_404(Customer, pk=pk)
    qs = SupportTicket.objects.filter(customer=customer, is_open=True).order_by("-id")
    page_obj = Paginator(qs, 2).get_page(request.GET.get("tpage", 1))
    return render(
        request,
        "tickets/customer_panel.html",
        {"customer": customer, "tickets": page_obj.object_list, "page_obj": page_obj},
    )


@require_POST
@permission_required("tickets.add_supportticket", raise_exception=True)
def quick_create_ticket(request: HttpRequest, pk: int) -> HttpResponse:
    """Handle POST from QuickTicketForm contributed into crm.customer.detail.sidebar."""
    customer = get_object_or_404(Customer, pk=pk)
    form = QuickTicketForm(request.POST)
    if form.is_valid():
        ticket = form.save(commit=False)
        ticket.customer = customer
        ticket.save()
        messages.success(request, f"Ticket '{ticket.subject}' created via ModelForm.")
    else:
        messages.error(request, "Invalid ticket form submission.")
    return redirect("crm_core:customer_detail", pk=customer.pk)


@require_POST
@vary_on_headers("HX-Request")
def quick_escalate(request: HttpRequest, pk: int) -> HttpResponse:
    """HTMX POST endpoint protected by django-rules object predicate."""
    customer = get_object_or_404(Customer, pk=pk)
    if not request.user.has_perm("crm_core.escalate_customer", customer):
        raise PermissionDenied("Not authorized to escalate this customer.")
    resp = render(
        request,
        "tickets/partials/escalate_toast.html",
        {"customer": customer},
    )
    return trigger_client_event(resp, "tickets:changed", {"customer_id": customer.pk})
