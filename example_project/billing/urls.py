"""Billing URLs."""

from __future__ import annotations

from django.urls import path

from billing import views

app_name = "billing"

urlpatterns = [
    path("", views.invoice_list, name="invoices"),
    path("customers/<int:pk>/send-reminder/", views.send_reminder, name="send_reminder"),
]
