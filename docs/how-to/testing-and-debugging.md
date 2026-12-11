# Testing and debugging slots

## Unit testing with `djslots.testing`

Build isolated snapshots in tests without mutating the startup registry:

```python
from djslots import Contribution, RenderMode, SlotSpec
from djslots.testing import (
    assert_contribution_contract,
    assert_no_lazy_queries,
    build_snapshot,
    override_snapshot,
    render_slot,
)

spec = SlotSpec(
    name="demo.sidebar",
    description="Sidebar",
    template="demo/default.html",
)
contrib = Contribution(
    id="demo.card",
    slot="demo.sidebar",
    context_fn=lambda _ctx: {"title": "Status", "body": "OK"},
)
snap = build_snapshot(slots=[spec], contributions=[contrib])

with override_snapshot(snap), assert_no_lazy_queries(max_queries=0):
    html = render_slot("demo.sidebar")
    assert "Status" in html

# Assert read-only rendering, query budget, and validator compliance
assert_contribution_contract(contrib, spec=spec, max_queries=0)

# Or target a specific slot version when multiple versions are declared
html_v1 = render_slot("demo.sidebar", version=1)
assert_contribution_contract(contrib, version=2, max_queries=0)
```

## Using the interactive DEBUG overlay

When `DEBUG=True` and `DJSLOTS["DEBUG_OVERLAY"]` is `True` (the default in `DEBUG`):

- Append `?slots=1` to enable the overlay (persists via the `djslots_overlay` cookie).
- Append `?slots=0` to disable the overlay and clear the cookie.
- Outlines are color-coded by slot state:
  - **Sky blue / Indigo:** `STABLE` (populated / empty)
  - **Purple:** `EXPERIMENTAL`
  - **Amber:** `DEPRECATED`

![DEBUG overlay showing stable, experimental, and deprecated slots](../assets/demo-overlay.png)

## Using the `/__djslots__/` inspector

Include `path("__djslots__/", include("djslots.urls"))` in `urls.py` to inspect all declared slots, render modes, contract versions, and per-contribution timing, query counts, and failure status in `DEBUG=True`:

![djslots Inspector view](../assets/demo-inspector.png)
