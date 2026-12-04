"""URL configuration for the djslots DEBUG inspector."""

from __future__ import annotations

from django.urls import path

from djslots.views import inspector_view

app_name = "djslots"

urlpatterns = [
    path("", inspector_view, name="inspector"),
]
