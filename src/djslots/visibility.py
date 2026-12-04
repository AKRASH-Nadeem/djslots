"""Visibility pipeline and per-request state for djslots."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from django.http import HttpRequest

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


class RequestSlotsState:
    """Per-request state stored on request._djslots (async-safe, no thread-locals)."""

    __slots__ = (
        "debug_events",
        "n_plus_one_warned",
        "overlay_script_injected",
        "perm_memo",
        "render_counts",
    )

    def __init__(self) -> None:
        self.perm_memo: dict[str, bool] = {}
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


def _check_permissions(contribution: Contribution, request: HttpRequest) -> bool:
    if not contribution.permissions:
        return True
    user = getattr(request, "user", None)
    if user is None:
        return False
    perm_memo = get_request_state(request).perm_memo
    for perm in contribution.permissions:
        allowed = perm_memo.get(perm)
        if allowed is None:
            allowed = bool(user.has_perm(perm))
            perm_memo[perm] = allowed
        if not allowed:
            return False
    return True


def is_visible(contribution: Contribution, ctx: SlotContext) -> bool:
    """Evaluate cheapest-first short-circuiting visibility pipeline."""
    if not _check_models(contribution, ctx):
        return False
    if not _check_permissions(contribution, ctx.request):
        return False
    if contribution.visible is not None:
        return bool(contribution.visible(ctx))
    return True


def explain_visibility(
    contribution: Contribution, ctx: SlotContext
) -> tuple[bool, tuple[str, ...]]:
    """Evaluate visibility and return (visible, reasons) for DEBUG inspection."""
    reasons: list[str] = []
    if not _check_models(contribution, ctx):
        reasons.append("MODEL_MISMATCH")
        return False, tuple(reasons)

    if contribution.permissions:
        user = getattr(ctx.request, "user", None)
        if user is None:
            reasons.append("NO_USER")
            return False, tuple(reasons)
        perm_memo = get_request_state(ctx.request).perm_memo
        for perm in contribution.permissions:
            allowed = perm_memo.get(perm)
            if allowed is None:
                allowed = bool(user.has_perm(perm))
                perm_memo[perm] = allowed
            if not allowed:
                reasons.append(f"PERMISSION_DENIED:{perm}")
                return False, tuple(reasons)

    if contribution.visible is not None and not contribution.visible(ctx):
        reasons.append("PREDICATE_FALSE")
        return False, tuple(reasons)

    return True, ()
