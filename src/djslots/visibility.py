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
        self.perm_memo: dict[str, bool] = {}
        self.feature_memo: dict[str, bool] = {}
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
    if not contribution.feature or conf.FEATURE_CHECKER is None:
        return True
    memo = get_request_state(ctx.request).feature_memo
    enabled = memo.get(contribution.feature)
    if enabled is None:
        enabled = bool(conf.FEATURE_CHECKER(contribution.feature, ctx))
        memo[contribution.feature] = enabled
    return enabled


def _check_single_perm(user: Any, perm: str, ctx: SlotContext, perm_memo: dict[str, bool]) -> bool:
    allowed = perm_memo.get(perm)
    if allowed is not None:
        return allowed
    if conf.PERMISSION_CHECKER is not None:
        allowed = bool(conf.PERMISSION_CHECKER(user, perm, ctx))
    else:
        cached = _get_user_perm_cache(user)
        allowed = perm in cached if cached is not None else bool(user.has_perm(perm))
    perm_memo[perm] = allowed
    return allowed


def _check_permissions(contribution: Contribution, ctx: SlotContext) -> bool:
    if not contribution.permissions:
        return True
    user = getattr(ctx.request, "user", None)
    if user is None:
        return False

    if conf.PERMISSION_CHECKER is None:
        if getattr(user, "is_anonymous", False) or getattr(user, "is_authenticated", True) is False:
            return False
        if getattr(user, "is_superuser", False) and getattr(user, "is_active", True):
            return True
        cached = _get_user_perm_cache(user)
        if cached is not None:
            return all(perm in cached for perm in contribution.permissions)

    perm_memo = get_request_state(ctx.request).perm_memo
    return all(_check_single_perm(user, perm, ctx, perm_memo) for perm in contribution.permissions)


def is_visible(contribution: Contribution, ctx: SlotContext) -> bool:
    """Evaluate cheapest-first short-circuiting visibility pipeline."""
    if not _check_models(contribution, ctx):
        return False
    if not _check_feature(contribution, ctx):
        return False
    if not _check_permissions(contribution, ctx):
        return False
    if contribution.visible is not None:
        return bool(contribution.visible(ctx))
    return True


def explain_visibility(
    contribution: Contribution, ctx: SlotContext
) -> tuple[bool, tuple[str, ...]]:
    """Evaluate visibility and return (visible, reasons) for DEBUG inspection."""
    if not _check_models(contribution, ctx):
        return False, ("MODEL_MISMATCH",)

    if not _check_feature(contribution, ctx):
        return False, (f"FEATURE_DISABLED:{contribution.feature}",)

    if contribution.permissions:
        user = getattr(ctx.request, "user", None)
        if user is None:
            return False, ("NO_USER",)
        if conf.PERMISSION_CHECKER is None and (
            getattr(user, "is_anonymous", False) or getattr(user, "is_authenticated", True) is False
        ):
            return False, (f"PERMISSION_DENIED:{contribution.permissions[0]}",)
        if not (
            conf.PERMISSION_CHECKER is None
            and getattr(user, "is_superuser", False)
            and getattr(user, "is_active", True)
        ):
            perm_memo = get_request_state(ctx.request).perm_memo
            for perm in contribution.permissions:
                if not _check_single_perm(user, perm, ctx, perm_memo):
                    return False, (f"PERMISSION_DENIED:{perm}",)

    if contribution.visible is not None and not contribution.visible(ctx):
        return False, ("PREDICATE_FALSE",)

    return True, ()
