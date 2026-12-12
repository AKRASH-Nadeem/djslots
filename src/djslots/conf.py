"""Resolved configuration constants for djslots.

All settings are resolved once at AppConfig.ready() into module-level constants
so the hot path never touches django.conf.settings.
"""

from __future__ import annotations

import importlib.util
import inspect
from collections.abc import Callable
from typing import Any

from django.apps import apps
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.utils.module_loading import import_string

DEBUG: bool = False
STRICT: bool = False
DEBUG_OVERLAY: bool = False
UI_MODULE_NAME: str = "ui"
SLOTS_MODULE_NAME: str = "slots"
MAX_SLOT_RENDERS_PER_REQUEST: int = 50
PERMISSION_CHECKER: Callable[[Any, str, Any], bool] | None = None
FEATURE_CHECKER: Callable[..., bool] | None = None
FEATURE_CHECKER_TAKES_CONTRIBUTION: bool = False
DEFAULT_FEATURE_CHECKER: Callable[[str, Any], bool] | None = None
USE_PERM_CACHE_FAST_PATH: bool = True

_MODEL_BACKENDS = frozenset({"django.contrib.auth.backends.ModelBackend"})


def _resolve_hook(value: Any, setting_name: str) -> Callable[..., bool] | None:
    if value is None:
        return None
    resolved = import_string(value) if isinstance(value, str) else value
    if not callable(resolved):
        raise ImproperlyConfigured(
            f"DJSLOTS[{setting_name!r}] must be a callable or dotted import path."
        )
    return resolved  # type: ignore[no-any-return]


def _takes_three_positional_args(fn: Callable[..., Any]) -> bool:
    try:
        sig = inspect.signature(fn)
    except (TypeError, ValueError):
        return False
    pos_count = 0
    for param in sig.parameters.values():
        if param.kind == inspect.Parameter.VAR_POSITIONAL:
            return True
        if param.kind in (
            inspect.Parameter.POSITIONAL_ONLY,
            inspect.Parameter.POSITIONAL_OR_KEYWORD,
        ):
            pos_count += 1
    return pos_count >= 3


def _eval_openfeature(req: Any, name: str) -> bool:
    from openfeature import api as of_api  # type: ignore[import-not-found]
    from openfeature.evaluation_context import (  # type: ignore[import-not-found]
        EvaluationContext,
    )

    user = getattr(req, "user", None)
    key = str(user.pk) if user and getattr(user, "is_authenticated", False) else "anon"
    return bool(
        of_api.get_client().get_boolean_value(name, False, EvaluationContext(targeting_key=key))
    )


def _build_default_feature_checker() -> Callable[[str, Any], bool] | None:
    """Build a zero-config feature checker from installed third-party flag libraries."""
    has_waffle = apps.is_installed("waffle")
    has_flags = apps.is_installed("flags")
    has_constance = apps.is_installed("constance")
    has_openfeature = importlib.util.find_spec("openfeature") is not None

    if not (has_waffle or has_flags or has_constance or has_openfeature):
        return None

    handlers: dict[str, Callable[[Any, str], bool]] = {}
    if has_waffle:
        from waffle import (  # type: ignore[import-not-found]
            flag_is_active,
            sample_is_active,
            switch_is_active,
        )

        handlers["waffle"] = lambda req, n: bool(flag_is_active(req, n))
        handlers["switch"] = lambda _req, n: bool(switch_is_active(n))
        handlers["sample"] = lambda _req, n: bool(sample_is_active(n))
    if has_flags:
        from flags.state import flag_enabled  # type: ignore[import-not-found]

        handlers["flags"] = lambda req, n: bool(flag_enabled(n, request=req))
    if has_constance:
        from constance import config as constance_config  # type: ignore[import-not-found]

        handlers["constance"] = lambda _req, n: bool(getattr(constance_config, n, False))
    if has_openfeature:
        handlers["of"] = _eval_openfeature

    bare_handler = handlers.get("waffle") or handlers.get("flags") or handlers.get("of")

    def _default_feature_checker(feature: str, ctx: Any) -> bool:
        negate = feature.startswith("!")
        clean = feature.lstrip("!")
        backend, _, name = clean.partition(":")
        fn = handlers.get(backend) if name else bare_handler
        val = fn(ctx.request, name or clean) if fn is not None else False
        return (not val) if negate else val

    return _default_feature_checker


def reload_conf() -> None:
    """Resolve settings.DJSLOTS into module-level constants."""
    global DEBUG, STRICT, DEBUG_OVERLAY, UI_MODULE_NAME, SLOTS_MODULE_NAME
    global MAX_SLOT_RENDERS_PER_REQUEST, PERMISSION_CHECKER, FEATURE_CHECKER
    global FEATURE_CHECKER_TAKES_CONTRIBUTION, DEFAULT_FEATURE_CHECKER, USE_PERM_CACHE_FAST_PATH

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
    FEATURE_CHECKER_TAKES_CONTRIBUTION = (
        _takes_three_positional_args(FEATURE_CHECKER) if FEATURE_CHECKER is not None else False
    )
    DEFAULT_FEATURE_CHECKER = (
        None if FEATURE_CHECKER is not None else _build_default_feature_checker()
    )

    backends = getattr(
        settings,
        "AUTHENTICATION_BACKENDS",
        ("django.contrib.auth.backends.ModelBackend",),
    )
    USE_PERM_CACHE_FAST_PATH = frozenset(backends).issubset(_MODEL_BACKENDS)
