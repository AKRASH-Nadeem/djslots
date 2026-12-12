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

## Supporting multiple concurrent slot versions

You can declare multiple `SlotSpec` versions for the same slot `name` so legacy templates can keep rendering `version=1` while migrated pages adopt `version=2`:

```python
declare(
    SlotSpec(
        name="crm.dashboard.subscriber_cards",
        description="Subscriber overview KPI cards (v1).",
        template="crm_core/partials/kpi_card_v1.html",
        version=1,
    )
)
declare(
    SlotSpec(
        name="crm.dashboard.subscriber_cards",
        description="Subscriber overview KPI cards (v2).",
        template="crm_core/partials/kpi_card_v2.html",
        version=2,
    )
)
```

Pin a host template to a specific contract version with `version=...` (omitting `version` resolves to the highest `Stability.STABLE` version, or highest declared version if none are stable):

```django
{% slot "crm.dashboard.subscriber_cards" version=1 %}
{% slot "crm.dashboard.subscriber_cards" version=2 %}
```

### Default version resolution & `RenderMode.AGGREGATE`

- **Default resolution:** When `{% slot "name" %}` omits `version=`, `djslots` selects the **highest `Stability.STABLE` version** (or the highest declared version if none are `STABLE`). Introducing a `v3` marked `Stability.EXPERIMENTAL` will not affect unpinned `v2` host pages or unpinned `Contribution(version=None)` plugins.
- **`RenderMode.AGGREGATE`:** Because `AGGREGATE` wraps all items in a single host `SlotSpec.template`, a single `{% slot %}` call renders one version at a time—pin `version=...` explicitly at `{% slot %}` during migration.

```mermaid
flowchart TD
    Tag["{% slot name version=V %}"] --> Alias["canonical = alias_to_canonical.get(name, name)"]
    Alias --> Ver{"V provided?"}
    Ver -->|Yes| Key["key = (canonical, V)"]
    Ver -->|No| Def["key = (canonical, default_versions[canonical])"]
    Key --> Lookup["spec = slots.get(key)<br/>contribs = by_slot.get(key, ())"]
    Def --> Lookup
    Lookup --> Render["Render with spec.template, spec.validator, and slot_ctx.slot_version = key[1]"]
```

![Concurrent v1 and v2 slot rendering in ?slots=1 overlay](../assets/demo-overlay-versions.png)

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

## Canary rollout of a new slot contract

Combine `{% slot ... version=... %}` with a lazy context processor backed by `django-waffle` or `django-rules` to roll out a new contract version (`version=3`) to staff or beta users without affecting the default (`version=2`):

```django
{% slot "crm.dashboard.subscriber_cards" version=slot_versions.subscriber_cards %}
```

- When `slot_versions.subscriber_cards` evaluates to `None`, `djslots` renders the default (`v2` `STABLE`).
- When the flag or preview permission is active, it evaluates to `3`, rendering `v3` (`EXPERIMENTAL`) and only contributions whose `version` range includes `3`.
- **Parity rule:** While a canary runs, ensure every contribution users expect on `v2` includes `3` in its `version` range (e.g., `version=">=2, <=3"`), and always pin third-party plugin contributions so promoting `v3` to `STABLE` does not silently move unpinned plugins.
