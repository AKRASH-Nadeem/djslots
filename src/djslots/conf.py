"""Resolved configuration constants for djslots.

All settings are resolved once at AppConfig.ready() into module-level constants
so the hot path never touches django.conf.settings.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.utils.module_loading import import_string

API_VERSION: int = 1

DEBUG: bool = False
STRICT: bool = False
DEBUG_OVERLAY: bool = False
UI_MODULE_NAME: str = "ui"
SLOTS_MODULE_NAME: str = "slots"
MAX_SLOT_RENDERS_PER_REQUEST: int = 50
PERMISSION_CHECKER: Callable[[Any, str, Any], bool] | None = None
FEATURE_CHECKER: Callable[[str, Any], bool] | None = None


def _resolve_hook(value: Any, setting_name: str) -> Callable[..., bool] | None:
    if value is None:
        return None
    resolved = import_string(value) if isinstance(value, str) else value
    if not callable(resolved):
        raise ImproperlyConfigured(
            f"DJSLOTS[{setting_name!r}] must be a callable or dotted import path."
        )
    return resolved  # type: ignore[no-any-return]


def reload_conf() -> None:
    """Resolve settings.DJSLOTS into module-level constants."""
    global DEBUG, STRICT, DEBUG_OVERLAY, UI_MODULE_NAME, SLOTS_MODULE_NAME
    global MAX_SLOT_RENDERS_PER_REQUEST, PERMISSION_CHECKER, FEATURE_CHECKER

    user_conf: dict[str, Any] = getattr(settings, "DJSLOTS", {})
    debug = bool(getattr(settings, "DEBUG", False))
    DEBUG = debug

    strict_setting = user_conf.get("STRICT")
    STRICT = debug if strict_setting is None else bool(strict_setting)

    DEBUG_OVERLAY = debug and bool(user_conf.get("DEBUG_OVERLAY", True))
    UI_MODULE_NAME = str(user_conf.get("UI_MODULE_NAME", "ui"))
    SLOTS_MODULE_NAME = str(user_conf.get("SLOTS_MODULE_NAME", "slots"))
    MAX_SLOT_RENDERS_PER_REQUEST = int(user_conf.get("MAX_SLOT_RENDERS_PER_REQUEST", 50))
    PERMISSION_CHECKER = _resolve_hook(user_conf.get("PERMISSION_CHECKER"), "PERMISSION_CHECKER")
    FEATURE_CHECKER = _resolve_hook(user_conf.get("FEATURE_CHECKER"), "FEATURE_CHECKER")
