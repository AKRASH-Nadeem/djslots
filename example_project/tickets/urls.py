"""Tickets URLs."""

from __future__ import annotations

from django.urls import path

from tickets import views

app_name = "tickets"

urlpatterns = [
    path("open/", views.open_tickets, name="open"),
    path("sla/", views.sla_breaches, name="sla"),
]
