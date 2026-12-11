"""DEBUG-only inspector view for djslots."""

from __future__ import annotations

from typing import Any

from django.conf import settings
from django.http import HttpRequest, HttpResponse, HttpResponseNotFound
from django.shortcuts import render

from djslots import registry
from djslots.render import get_debug_events
from djslots.visibility import DebugRenderEvent


def _aggregate_latest_events(
    events: list[DebugRenderEvent],
) -> dict[tuple[str, int], DebugRenderEvent]:
    """Return the latest render pass per (contribution_id, slot_version), aggregating batches."""
    latest_seq: dict[tuple[str, int], int] = {}
    latest_single: dict[tuple[str, int], DebugRenderEvent] = {}
    grouped: dict[tuple[str, int, int], list[DebugRenderEvent]] = {}

    for ev in events:
        key = (ev.contribution_id, ev.slot_version)
        latest_seq[key] = ev.render_seq
        latest_single[key] = ev
        if ev.render_seq:
            grouped.setdefault((ev.contribution_id, ev.slot_version, ev.render_seq), []).append(ev)

    aggregated: dict[tuple[str, int], DebugRenderEvent] = {}
    for key, seq in latest_seq.items():
        if seq == 0:
            aggregated[key] = latest_single[key]
            continue
        batch = grouped[(key[0], key[1], seq)]
        if len(batch) == 1:
            aggregated[key] = batch[0]
            continue
        first = batch[0]
        first_err = next((e.error for e in batch if e.error), "")
        aggregated[key] = DebugRenderEvent(
            slot=first.slot,
            contribution_id=first.contribution_id,
            weight=first.weight,
            visible=first.visible,
            reasons=first.reasons,
            duration_ms=sum(e.duration_ms for e in batch),
            queries=sum(e.queries for e in batch),
            error=first_err,
            render_seq=seq,
            slot_version=first.slot_version,
        )
    return aggregated


def inspector_view(request: HttpRequest) -> HttpResponse:
    """Render the /__djslots__/ inspector page (DEBUG only)."""
    if not settings.DEBUG:
        return HttpResponseNotFound()

    snap = registry._snapshot
    events = get_debug_events()
    latest_by_id = _aggregate_latest_events(events)

    slot_rows: list[dict[str, Any]] = []
    for slot_key in sorted(snap.slots):
        spec = snap.slots[slot_key]
        contribs = snap.by_slot.get(slot_key, ())
        contrib_rows = []
        for c in contribs:
            ev = latest_by_id.get((c.id, spec.version))
            tpl_display = (
                c.template if c.template else (f"{spec.template} (host)" if spec.template else "—")
            )
            contrib_rows.append(
                {
                    "id": c.id,
                    "app": c.id.split(".", 1)[0],
                    "template": tpl_display,
                    "version": str(c.version) if c.version is not None else "—",
                    "weight": c.weight,
                    "permissions": ", ".join(c.permissions) if c.permissions else "—",
                    "last_ms": f"{ev.duration_ms:.2f}" if ev and ev.visible else "—",
                    "last_queries": ev.queries if ev and ev.visible else "—",
                    "status": (
                        "error: " + ev.error
                        if ev and ev.error
                        else (
                            "hidden (" + ", ".join(ev.reasons) + ")"
                            if ev and not ev.visible
                            else ("visible" if ev else "not rendered yet")
                        )
                    ),
                }
            )
        slot_rows.append(
            {
                "name": spec.name,
                "description": spec.description,
                "version": spec.version,
                "render_mode": spec.render_mode.value,
                "items_key": spec.items_key,
                "stability": spec.stability.value,
                "since": spec.since,
                "deprecated_in": spec.deprecated_in,
                "replacement": spec.replacement,
                "aliases": ", ".join(spec.aliases) if spec.aliases else "—",
                "contributions": contrib_rows,
            }
        )

    return render(
        request,
        "djslots/inspector.html",
        {
            "slots": slot_rows,
            "undeclared": snap.undeclared_contributions,
            "total_slots": len(snap.slots),
            "total_contributions": len(snap.by_id),
        },
    )
