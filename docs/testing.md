# Testing & Tooling

## `djslots.testing` Helpers

`djslots` ships unit-testing helpers in `djslots.testing` so you can test slots and contributions without mutating the global startup registry permanently:

- `build_snapshot(slots=..., contributions=...)` — Construct an isolated frozen `Snapshot`.
- `override_snapshot(snapshot)` — Context manager to swap the active snapshot inside tests. It is allowed when `DEBUG=True` or while pytest is running.
- `render_slot(name, request=None, user=None, **kwargs)` — Render a slot directly in Python without writing a template.

```python
from djslots import SlotSpec, TemplateContribution
from djslots.testing import build_snapshot, override_snapshot, render_slot

snap = build_snapshot(
    slots=[SlotSpec(name="demo.sidebar", description="Sidebar")],
    contributions=[TemplateContribution(id="demo.card", slot="demo.sidebar", template="demo/card.html")],
)

with override_snapshot(snap):
    html = render_slot("demo.sidebar")
    assert "expected text" in html
```

## Management Commands & Inspector

- `python manage.py check_slots` — Validate slot declarations, contributions, templates, URL names, and permissions.
- `python manage.py list_slots` — List all declared slots and their registered contributions.
- `python manage.py export_slot_catalog` — Export the slot catalog as JSON.
- `/__djslots__/` — Built-in inspector view (when `djslots.urls` is included in `DEBUG=True`).
- `?slots=1` / `?slots=0` — Interactive DEBUG overlay.

### Visual Tooling (`/__djslots__/` & `?slots=1`)

The `/__djslots__/` inspector lists every declared slot, its stability, accepted kinds, and registered contributions (including `#partial` paths and error states):

![djslots Inspector view at /__djslots__/](assets/inspector-overview.png)

Clicking any slot badge in the `?slots=1` overlay reveals the slot name, contribution count, and contributing IDs (with one-click copy):

![Interactive ?slots=1 overlay badge tooltip on Customer Detail](assets/detail-tooltip.png)
