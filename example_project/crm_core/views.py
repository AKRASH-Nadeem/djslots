"""Views for crm_core."""

from __future__ import annotations

from django.apps import apps
from django.db.models import Prefetch
from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, render
from django.views.decorators.vary import vary_on_headers

from billing.models import Invoice
from crm_core.integrations import get_guardian_checker
from crm_core.models import Customer, EquipmentNote
from djslots.registry import get_snapshot


def dashboard(request: HttpRequest) -> HttpResponse:
    if request.GET.get("clear_ab") == "1" and hasattr(request, "session"):
        request.session.pop("ab_exposures", None)
    return render(
        request,
        "crm_core/dashboard.html",
        {
            "page_title": "ISP CRM Dashboard",
            "customer_count": Customer.objects.count(),
        },
    )


def customer_list(request: HttpRequest) -> HttpResponse:
    customers = list(
        Customer.objects.prefetch_related(
            Prefetch(
                "invoices",
                queryset=Invoice.objects.filter(is_paid=False),
                to_attr="unpaid_invoices",
            )
        )
    )
    get_guardian_checker(request).prefetch_perms(customers)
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


@vary_on_headers("HX-Request")
def htmx_activity_feed(request: HttpRequest) -> HttpResponse:
    """HTMX partial endpoint demonstrating HX-Request overlay script suppression."""
    return render(request, "crm_core/partials/htmx_activity_fragment.html")


@vary_on_headers("HX-Request")
def slot_fragment(request: HttpRequest, name: str) -> HttpResponse:
    """Generic host endpoint to re-render an opt-in slot via HTMX."""
    spec = get_snapshot().get_spec(name)
    if spec is None or not spec.meta.get("htmx_refresh"):
        raise Http404(f"Slot {name!r} does not allow HTMX refresh.")
    obj = None
    model_label = spec.meta.get("object_model")
    if model_label:
        pk = request.GET.get("pk")
        if not pk:
            raise Http404("Missing 'pk' query parameter for object-scoped slot.")
        model_cls = apps.get_model(model_label)
        obj = get_object_or_404(model_cls, pk=pk)
    return render(
        request,
        "crm_core/slot_fragment.html",
        {"slot_name": name, "object": obj, "slot_version": spec.version},
    )
