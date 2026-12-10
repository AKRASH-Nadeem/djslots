"""DEBUG-only inspector view for djslots."""

from __future__ import annotations

from typing import Any

from django.conf import settings
from django.http import HttpRequest, HttpResponse, HttpResponseNotFound
from django.shortcuts import render

from djslots import registry
from djslots.render import get_debug_events


def inspector_view(request: HttpRequest) -> HttpResponse:
    """Render the /__djslots__/ inspector page (DEBUG only)."""
    if not settings.DEBUG:
        return HttpResponseNotFound()

    snap = registry._snapshot
    events = get_debug_events()
    latest_by_id = {ev.contribution_id: ev for ev in events}

    slot_rows: list[dict[str, Any]] = []
    for slot_name in sorted(snap.canonical_slots):
        spec = snap.canonical_slots[slot_name]
        contribs = snap.by_slot.get(slot_name, ())
        contrib_rows = []
        for c in contribs:
            ev = latest_by_id.get(c.id)
            contrib_rows.append(
                {
                    "id": c.id,
                    "app": c.id.split(".", 1)[0],
                    "kind": type(c).__name__,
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
                "stability": spec.stability.value,
                "since": spec.since,
                "kinds": ", ".join(sorted(kind.__name__ for kind in spec.kinds)),
                "data_type": spec.data_type.__name__ if spec.data_type else "—",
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
