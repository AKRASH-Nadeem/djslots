# Contract versioning and lifecycle

## Versioning slot contracts

Every `SlotSpec` carries a positive-integer contract `version: int = 1`. When you make a breaking change to a slot's template variables or `validator` contract, increment `version`:

```python
declare(
    SlotSpec(
        name="crm.dashboard.subscriber_cards",
        description="Subscriber overview KPI cards.",
        template="crm_core/partials/kpi_card.html",
        version=2,
    )
)
```

Contributions can leave `version=None` (unpinned, ideal for same-repository apps) or pin an exact version or operator range:

```python
contribute(
    Contribution(
        id="billing.subscriber_mrr_card",
        slot="crm.dashboard.subscriber_cards",
        version=">=2, <4",  # supports v2 and v3
        context_fn=...,
    )
)
```

If a slot is outside a contribution's `version` constraint, `manage.py check_slots` fails with `djslots.E011`, `STRICT=True` raises `ValueError`, and `STRICT=False` safely skips the contribution in production.

## Supporting multiple slot versions from one plugin

Use a range on `Contribution.version` and inspect `ctx.slot_version` (or `{{ slot_ctx.slot_version }}` in templates) instead of registering duplicate contributions:

```python
def build_kpi(ctx: SlotContext) -> dict[str, object]:
    if ctx.slot_version == 1:
        return {"label": "MRR", "amount": "$4,250"}
    return {"title": "Monthly Recurring Revenue", "value": "$4,250"}

contribute(
    Contribution(
        id="billing.mrr",
        slot="crm.dashboard.subscriber_cards",
        version=">=1, <=2",
        context_fn=build_kpi,
    )
)
```

## Managing `EXPERIMENTAL` slots

Mark new, unstable slots with `stability=Stability.EXPERIMENTAL`. Plugins targeting an experimental slot emit `djslots.W030` in `check_slots` unless they explicitly opt in with `allow_experimental=True`:

```python
contribute(
    Contribution(
        id="tickets.activity_events",
        slot="crm.dashboard.activity_feed",
        allow_experimental=True,
        context_fn=...,
    )
)
```

## Deprecating slots and using aliases

Mark retiring slots with `Stability.DEPRECATED`, `deprecated_in`, `replacement`, and optional `aliases`:

```python
declare(
    SlotSpec(
        name="crm.dashboard.legacy_banner",
        description="Legacy dashboard notice slot.",
        template="crm_core/partials/legacy_banner.html",
        allow_custom_template=False,
        stability=Stability.DEPRECATED,
        deprecated_in="0.2",
        replacement="crm.dashboard.widgets",
        aliases=("crm.dashboard.old_banner",),
    )
)
```

- Deprecated slots continue rendering normally during the grace period.
- `manage.py check_slots` emits `djslots.W020` with the exact `deprecated_in` and `replacement` migration hint.
- In `?slots=1` DEBUG overlay, deprecated slots highlight in **amber** and experimental slots highlight in **purple**, displaying the migration target in the hover popover:

![DEBUG overlay popover showing deprecated slot version, stability, and migration target](../assets/demo-overlay-popover.png)
