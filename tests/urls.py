"""URL configuration for djslots tests."""

from __future__ import annotations

from django.http import HttpResponse
from django.urls import include, path


def dummy_view(request, pk=None):  # type: ignore[no-untyped-def]
    return HttpResponse("ok")


urlpatterns = [
    path("", dummy_view, name="home"),
    path("items/<int:pk>/", dummy_view, name="item_detail"),
    path("billing/", dummy_view, name="billing_home"),
    path("tickets/", dummy_view, name="tickets_home"),
    path("__djslots__/", include("djslots.urls")),
]
