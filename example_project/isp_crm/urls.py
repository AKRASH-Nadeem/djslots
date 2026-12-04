"""Root URLs for the ISP CRM example project."""

from __future__ import annotations

from django.conf import settings
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("crm_core.urls")),
    path("billing/", include("billing.urls")),
    path("tickets/", include("tickets.urls")),
]

if settings.DEBUG:
    urlpatterns += [path("__djslots__/", include("djslots.urls"))]
