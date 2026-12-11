# Batching and context validation

## Contribution-side batching (`RenderMode.ITEM`)

In `RenderMode.ITEM` (the default), a single `Contribution` can emit multiple rendered elements by returning a `list[dict]` from `context_fn`—including from a **single aggregated ORM query**. `djslots` validates and renders each dictionary independently:

```python
from django.db.models import Count
from crm_core.models import Customer
from djslots import Contribution, SlotContext, contribute

def _kpi_batch(ctx: SlotContext) -> list[dict[str, object]]:
    rows = Customer.objects.values("status").annotate(total=Count("id"))  # (1)!
    counts = {row["status"]: row["total"] for row in rows}
    active = counts.get("Active", 0)
    past_due = counts.get("Past Due", 0)
    return [
        {"title": f"Total Subscribers (v{ctx.slot_version})", "value": str(active + past_due)},
        {"title": "Active Plans", "value": str(active), "color": "#16a34a"},
        {"title": "Past Due", "value": str(past_due), "color": "#dc2626"},
    ]

contribute(
    Contribution(
        id="crm_core.subscriber_kpis_batch",
        slot="crm.dashboard.subscriber_cards",
        context_fn=_kpi_batch,
    )
)
```
{ .annotate }

1. Executes **1** SQL `GROUP BY` query to populate 3 independent KPI cards, counted as `q=1` in `/__djslots__/`.

- **Per-item failure isolation:** In `STRICT=False` mode, if one dictionary in the batch fails `validator` or template rendering (such as a missing required key), only that item is isolated/logged—the remaining items in the batch still render, and `/__djslots__/` aggregates the batch's total `duration_ms`, `queries`, and `error`.
- **Empty list (`[]`):** Returning `[]` renders nothing and does not invoke `validator`.

## Slot-side per-contribution loops (`RenderMode.LIST`)

When each contribution needs to render a wrapper around its own list (such as a feed card with an internal `{% for %}` loop) and the slot wants to validate the list as a whole (e.g., max length or uniqueness), use `RenderMode.LIST`:

```python
def _validate_activity_list(events: list[dict[str, object]]) -> None:
    if len(events) > 10:
        raise ValueError("Activity feed supports at most 10 events per contribution.")
    for ev in events:
        if not ev.get("actor") or not ev.get("summary"):
            raise ValueError("Each activity event requires 'actor' and 'summary'.")

declare(
    SlotSpec(
        name="crm.dashboard.activity_feed",
        description="Live activity feed.",
        template="crm_core/partials/activity_feed.html",
        allow_custom_template=False,
        render_mode=RenderMode.LIST,
        items_key="events",
        validator=_validate_activity_list,
    )
)
```

- `context_fn` **must** return `list[dict]` (returning a `dict` raises `TypeError`).
- Returning `[]` skips `validator` and skips rendering the wrapper template.

## Whole-slot aggregation (`RenderMode.AGGREGATE`)

When multiple apps contribute items into one shared container (such as a `<nav><ul>...</ul></nav>` or `<div class="btn-group">...</div>`), use `RenderMode.AGGREGATE`:

- `allow_custom_template` must be `False`.
- Each contribution's `context_fn` returns either a `dict` or a `list[dict]`.
- `SlotSpec.validator(item_dict)` runs on each item during collection; invalid items are isolated without breaking other plugins' items.
- All valid items are merged in `(contribution.weight, contribution.id)` order and passed once to `SlotSpec.template` under `items_key`.

## Writing `SlotSpec.validator` functions

Validators raise `ValueError` or `TypeError` when a contribution's context violates the slot contract. They execute in **both production and `DEBUG`** inside the failure boundary:

- **`STRICT=True`** (default when `DEBUG=True`): raises immediately during rendering.
- **`STRICT=False`** (default when `DEBUG=False`): logs the exception, emits `contribution_failed`, and skips the invalid item (or renders an inline `djslots-error` box if `DEBUG=True`).
