"""Resolution for typed, host-rendered slot data providers."""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from typing import Any

from django.db import connection

from djslots import conf, registry
from djslots.contributions import DataItem, DataProviderContribution, SlotContext
from djslots.signals import contribution_failed
from djslots.visibility import (
    DebugRenderEvent,
    explain_visibility,
    get_request_state,
    is_visible,
)

logger = logging.getLogger("djslots")


@dataclass(frozen=True, slots=True)
class ResolvedDataItem:
    """A provider value with a stable slot-local identifier and ordering."""

    id: str
    key: str
    value: Any
    weight: int
    contribution_id: str


def build_slot_data(slot_name: str, ctx: SlotContext) -> list[ResolvedDataItem]:
    """Resolve visible providers once and return their typed, ordered values."""
    snapshot = registry._snapshot
    spec = snapshot.slots.get(slot_name)
    if spec is None or spec.data_type is None:
        return []

    if conf.DEBUG:
        state = get_request_state(ctx.request)
        render_count = state.render_counts.get(slot_name, 0) + 1
        state.render_counts[slot_name] = render_count
        if (
            render_count > conf.MAX_SLOT_RENDERS_PER_REQUEST
            and slot_name not in state.n_plus_one_warned
        ):
            state.n_plus_one_warned.add(slot_name)
            logger.warning(
                "Slot %r resolved %d times in one request; a data slot may be inside a loop.",
                slot_name,
                render_count,
            )

    resolved: list[tuple[int, int, str, str, ResolvedDataItem]] = []
    for contribution in snapshot.by_slot.get(slot_name, ()):
        if not isinstance(contribution, DataProviderContribution):
            continue

        reasons: tuple[str, ...] = ()
        if conf.DEBUG:
            visible, reasons = explain_visibility(contribution, ctx)
        else:
            visible = is_visible(contribution, ctx)
        if not visible:
            if conf.DEBUG:
                from djslots.render import _DEBUG_RING_BUFFER

                _DEBUG_RING_BUFFER.append(
                    DebugRenderEvent(
                        slot=slot_name,
                        contribution_id=contribution.id,
                        weight=contribution.weight,
                        visible=False,
                        reasons=reasons,
                    )
                )
            continue

        from djslots.render import _DEBUG_RING_BUFFER, _QueryCounter

        query_counter = _QueryCounter()
        started = time.perf_counter()
        error_label = ""
        try:
            if conf.DEBUG:
                with connection.execute_wrapper(query_counter):
                    provided = list(contribution.provide(ctx))
            else:
                provided = list(contribution.provide(ctx))
            seen_keys: set[str] = set()
            provider_items: list[tuple[int, int, str, str, ResolvedDataItem]] = []
            for item in provided:
                if not isinstance(item, DataItem):
                    raise TypeError(
                        f"Data provider {contribution.id!r} returned "
                        f"{type(item).__name__}; expected DataItem."
                    )
                if item.key in seen_keys:
                    raise ValueError(
                        f"Data provider {contribution.id!r} returned duplicate key {item.key!r}."
                    )
                seen_keys.add(item.key)
                if not isinstance(item.value, spec.data_type):
                    raise TypeError(
                        f"Data provider {contribution.id!r} item {item.key!r} returned "
                        f"{type(item.value).__name__}; slot {spec.name!r} requires "
                        f"{spec.data_type.__name__}."
                    )
                resolved_item = ResolvedDataItem(
                    id=f"{contribution.id}:{item.key}",
                    key=item.key,
                    value=item.value,
                    weight=item.weight,
                    contribution_id=contribution.id,
                )
                provider_items.append(
                    (
                        contribution.weight,
                        item.weight,
                        contribution.id,
                        item.key,
                        resolved_item,
                    )
                )
            resolved.extend(provider_items)
        except Exception as exc:
            error_label = f"{type(exc).__name__}: {exc}"
            if conf.STRICT:
                raise
            logger.exception(
                "Data provider %s failed in slot %s",
                contribution.id,
                slot_name,
                extra={
                    "slot": slot_name,
                    "contribution_id": contribution.id,
                    "app": contribution.id.split(".", 1)[0],
                },
            )
            contribution_failed.send(
                sender=type(contribution),
                contribution=contribution,
                slot=slot_name,
                exc=exc,
                request=ctx.request,
            )
        finally:
            if conf.DEBUG:
                _DEBUG_RING_BUFFER.append(
                    DebugRenderEvent(
                        slot=slot_name,
                        contribution_id=contribution.id,
                        weight=contribution.weight,
                        visible=True,
                        reasons=(),
                        duration_ms=(time.perf_counter() - started) * 1000,
                        queries=query_counter.count,
                        error=error_label,
                    )
                )

    resolved.sort(key=lambda row: row[:4])
    return [row[4] for row in resolved]
