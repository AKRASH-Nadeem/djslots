"""Django AppConfig for djslots."""

from __future__ import annotations

from django.apps import AppConfig


class DjslotsConfig(AppConfig):
    """Discovers slots and contributions and freezes the registry on startup."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "djslots"
    label = "djslots"
    verbose_name = "Django UI Slots"

    def ready(self) -> None:
        from djslots import checks, conf, discovery  # noqa: F401
        from djslots.templatetags import djslots as djslots_tags

        conf.reload_conf()
        discovery.discover_and_freeze()
        djslots_tags.rebind_slot_tag()
