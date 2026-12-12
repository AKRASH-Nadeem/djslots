"""URLs for crm_core."""

from __future__ import annotations

from django.urls import path

from crm_core import views

app_name = "crm_core"

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("customers/", views.customer_list, name="customer_list"),
    path("customers/<int:pk>/", views.customer_detail, name="customer_detail"),
    path("htmx/activity-feed/", views.htmx_activity_feed, name="htmx_activity_feed"),
    path("slots/<str:name>/fragment/", views.slot_fragment, name="slot_fragment"),
]
