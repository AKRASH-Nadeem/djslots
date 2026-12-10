"""URLs for crm_core."""

from __future__ import annotations

from django.urls import path

from crm_core import views

app_name = "crm_core"

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("dashboard-summary/", views.dashboard_summary, name="dashboard_summary"),
    path("customers/", views.customer_list, name="customer_list"),
    path("customers/<int:pk>/", views.customer_detail, name="customer_detail"),
]
