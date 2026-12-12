"""Tickets URLs."""

from __future__ import annotations

from django.urls import path

from tickets import views

app_name = "tickets"

urlpatterns = [
    path("open/", views.open_tickets, name="open"),
    path("sla/", views.sla_breaches, name="sla"),
    path("customers/<int:pk>/panel/", views.customer_panel_partial, name="customer_panel"),
    path("customers/<int:pk>/escalate/", views.quick_escalate, name="quick_escalate"),
    path("customers/<int:pk>/quick-create/", views.quick_create_ticket, name="quick_create"),
]
