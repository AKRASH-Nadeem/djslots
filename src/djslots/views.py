"""DEBUG-only inspector view for djslots."""

from __future__ import annotations

from typing import Any

from django.conf import settings
from django.http import HttpRequest, HttpResponse, HttpResponseNotFound
from django.shortcuts import render

from djslots import registry
from djslots.render import get_debug_events
from djslots.visibility import DebugRenderEvent


def _aggregate_latest_events(events: list[DebugRenderEvent]) -> dict[str, DebugRenderEvent]:
    """Return the latest render pass per contribution_id, aggregating batch items."""
    latest_seq: dict[str, int] = {}
    latest_single: dict[str, DebugRenderEvent] = {}
    grouped: dict[tuple[str, int], list[DebugRenderEvent]] = {}

    for ev in events:
        latest_seq[ev.contribution_id] = ev.render_seq
        latest_single[ev.contribution_id] = ev
        if ev.render_seq:
            grouped.setdefault((ev.contribution_id, ev.render_seq), []).append(ev)

    aggregated: dict[str, DebugRenderEvent] = {}
    for cid, seq in latest_seq.items():
        if seq == 0:
            aggregated[cid] = latest_single[cid]
            continue
        batch = grouped[(cid, seq)]
        if len(batch) == 1:
            aggregated[cid] = batch[0]
            continue
        first = batch[0]
        first_err = next((e.error for e in batch if e.error), "")
        aggregated[cid] = DebugRenderEvent(
            slot=first.slot,
            contribution_id=first.contribution_id,
            weight=first.weight,
            visible=first.visible,
            reasons=first.reasons,
            duration_ms=sum(e.duration_ms for e in batch),
            queries=sum(e.queries for e in batch),
            error=first_err,
            render_seq=seq,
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
    for slot_name in sorted(snap.canonical_slots):
        spec = snap.canonical_slots[slot_name]
        contribs = snap.by_slot.get(slot_name, ())
        contrib_rows = []
        for c in contribs:
            ev = latest_by_id.get(c.id)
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
            "total_slots": len(snap.canonical_slots),
            "total_contributions": len(snap.by_id),
        },
    )
