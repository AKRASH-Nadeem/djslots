"""Autodiscovery of slots.py and ui.py modules across installed Django apps."""

from __future__ import annotations

from django.utils.module_loading import autodiscover_modules

from djslots import conf, registry


def discover_and_freeze() -> registry.Snapshot:
    """Run Phase 1 (DECLARE), Phase 2 (DISCOVER), and Phase 4 (FREEZE)."""
    registry.begin_discovery()
    autodiscover_modules(conf.SLOTS_MODULE_NAME)
    autodiscover_modules(conf.UI_MODULE_NAME)
    return registry.finalize_discovery()
