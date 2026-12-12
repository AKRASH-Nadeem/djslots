"""Visibility pipeline and per-request state for djslots."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from django.http import HttpRequest

from djslots import conf
from djslots.contributions import Contribution, SlotContext


@dataclass(slots=True)
class DebugRenderEvent:
    """Recorded in DEBUG mode for the /__djslots__/ inspector."""

    slot: str
    contribution_id: str
    weight: int
    visible: bool
    reasons: tuple[str, ...]
    duration_ms: float = 0.0
    queries: int = 0
    error: str = ""
    render_seq: int = 0
    slot_version: int = 1


class RequestSlotsState:
    """Per-request state stored on request._djslots (async-safe, no thread-locals)."""

    __slots__ = (
        "alias_warned",
        "debug_events",
        "feature_memo",
        "n_plus_one_warned",
        "overlay_script_injected",
        "perm_memo",
        "render_counts",
    )

    def __init__(self) -> None:
        self.alias_warned: set[str] = set()
        self.perm_memo: dict[Any, bool] = {}
        self.feature_memo: dict[Any, bool] = {}
        self.render_counts: dict[str, int] = {}
        self.n_plus_one_warned: set[str] = set()
        self.overlay_script_injected: bool = False
        self.debug_events: list[DebugRenderEvent] = []


def get_request_state(request: HttpRequest) -> RequestSlotsState:
    """Lazily initialize and return request._djslots."""
    state: RequestSlotsState | None = getattr(request, "_djslots", None)
    if state is None:
        state = RequestSlotsState()
        request._djslots = state  # type: ignore[attr-defined]
    return state


def _memo_key(key: str, ctx: SlotContext) -> Any:
    """Return key when unscoped, or (key, type, pk_or_id) when an object kwarg is present."""
    obj = ctx.kwargs.get("object")
    if obj is None:
        return key
    pk = getattr(obj, "pk", None)
    return (key, type(obj), pk if pk is not None else id(obj))


def _check_models(contribution: Contribution, ctx: SlotContext) -> bool:
    if not contribution.models:
        return True
    obj: Any = ctx.kwargs.get("object")
    if obj is None:
        return False
    meta = getattr(obj, "_meta", None)
    label_lower: str | None = getattr(meta, "label_lower", None)
    return label_lower in contribution.models


def _get_user_perm_cache(user: Any) -> set[str] | frozenset[str] | None:
    """Return Django's native _perm_cache set if already populated on user or _wrapped."""
    cached = getattr(user, "_perm_cache", None)
    if isinstance(cached, (set, frozenset)):
        return cached
    wrapped = getattr(user, "_wrapped", None)
    if wrapped is not None:
        cached = getattr(wrapped, "_perm_cache", None)
        if isinstance(cached, (set, frozenset)):
            return cached
    return None


def _check_feature(contribution: Contribution, ctx: SlotContext) -> bool:
    if not contribution.feature:
        return True
    checker = conf.FEATURE_CHECKER or conf.DEFAULT_FEATURE_CHECKER
    if checker is None:
        return True
    memo = get_request_state(ctx.request).feature_memo
    mkey = _memo_key(contribution.feature, ctx)
    enabled = memo.get(mkey)
    if enabled is None:
        if conf.FEATURE_CHECKER is not None:
            if conf.FEATURE_CHECKER_TAKES_CONTRIBUTION:
                enabled = bool(conf.FEATURE_CHECKER(contribution.feature, ctx, contribution))
            else:
                enabled = bool(conf.FEATURE_CHECKER(contribution.feature, ctx))
        else:
            enabled = bool(checker(contribution.feature, ctx))
        memo[mkey] = enabled
    return enabled


def _check_single_perm(user: Any, perm: str, ctx: SlotContext, perm_memo: dict[Any, bool]) -> bool:
    mkey = _memo_key(perm, ctx)
    allowed = perm_memo.get(mkey)
    if allowed is not None:
        return allowed
    if conf.PERMISSION_CHECKER is not None:
        allowed = bool(conf.PERMISSION_CHECKER(user, perm, ctx))
    else:
        cached = _get_user_perm_cache(user) if conf.USE_PERM_CACHE_FAST_PATH else None
        allowed = perm in cached if cached is not None else bool(user.has_perm(perm))
    perm_memo[mkey] = allowed
    return allowed


def _check_permissions_reason(contribution: Contribution, ctx: SlotContext) -> str | None:
    """Return None if permissions pass, or the failure reason string."""
    if not contribution.permissions:
        return None
    user = getattr(ctx.request, "user", None)
    if user is None:
        return "NO_USER"

    if conf.PERMISSION_CHECKER is None:
        if getattr(user, "is_anonymous", False) or getattr(user, "is_authenticated", True) is False:
            return f"PERMISSION_DENIED:{contribution.permissions[0]}"
        if getattr(user, "is_superuser", False) and getattr(user, "is_active", True):
            return None
        if conf.USE_PERM_CACHE_FAST_PATH:
            cached = _get_user_perm_cache(user)
            if cached is not None:
                for perm in contribution.permissions:
                    if perm not in cached:
                        return f"PERMISSION_DENIED:{perm}"
                return None

    perm_memo = get_request_state(ctx.request).perm_memo
    for perm in contribution.permissions:
        if not _check_single_perm(user, perm, ctx, perm_memo):
            return f"PERMISSION_DENIED:{perm}"
    return None


def _eval_visibility(contribution: Contribution, ctx: SlotContext) -> str | None:
    """Evaluate cheapest-first pipeline: models -> permissions -> feature -> visible."""
    if not _check_models(contribution, ctx):
        return "MODEL_MISMATCH"
    perm_reason = _check_permissions_reason(contribution, ctx)
    if perm_reason is not None:
        return perm_reason
    if not _check_feature(contribution, ctx):
        return f"FEATURE_DISABLED:{contribution.feature}"
    if contribution.visible is not None and not contribution.visible(ctx):
        return "PREDICATE_FALSE"
    return None


def is_visible(contribution: Contribution, ctx: SlotContext) -> bool:
    """Evaluate short-circuiting visibility pipeline."""
    return _eval_visibility(contribution, ctx) is None


def explain_visibility(
    contribution: Contribution, ctx: SlotContext
) -> tuple[bool, tuple[str, ...]]:
    """Evaluate visibility and return (visible, reasons) for DEBUG inspection."""
    reason = _eval_visibility(contribution, ctx)
    return (True, ()) if reason is None else (False, (reason,))
