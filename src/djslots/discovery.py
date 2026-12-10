"""Autodiscovery of slots.py and ui.py modules across installed Django apps."""

from __future__ import annotations

from django.utils.module_loading import autodiscover_modules

from djslots import conf, registry


def discover_and_freeze() -> registry.Snapshot:
    """Run Phase 1 (DECLARE), Phase 2 (DISCOVER), and Phase 4 (FREEZE)."""
    registry.begin_discovery()
    for module_name in (conf.SLOTS_MODULE_NAME, conf.UI_MODULE_NAME):
        try:
            autodiscover_modules(module_name)
        except Exception as exc:
            exc.add_note(
                f"djslots failed while discovering {module_name!r} modules. "
                "Use the traceback to locate the failing module, then fix the error "
                "and rerun manage.py check_slots."
            )
            raise
    return registry.finalize_discovery()
