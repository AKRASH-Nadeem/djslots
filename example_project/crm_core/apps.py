"""AppConfig for crm_core."""

from __future__ import annotations

from django.apps import AppConfig


class CrmCoreConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "crm_core"
