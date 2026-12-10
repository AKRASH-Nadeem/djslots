# Slot API

## `SlotSpec` & `declare()`

Host apps declare slots in `slots.py` using `declare(SlotSpec(...))`:

```python
from djslots import SlotSpec, TemplateContribution, declare

declare(
    SlotSpec(
        name="crm.customer.detail.sidebar",
        description="Panels displayed in the customer detail sidebar.",
        kinds=frozenset({TemplateContribution}),
        context={"object": object},
        placeholder="crm/slots/panel_placeholder.html",
        placeholder_in_prod=False,
        since="0.1",
        meta={"accepts": "panel"},
    )
)
```

`SlotSpec.meta` is frozen into an immutable mapping at registration time.

## Template Tags (`{% load djslots %}`)

- `{% slot "slot.name" object=customer %}` — Renders visible `TemplateContribution` and `CallableContribution` items (or `placeholder` when 0 contributions are visible in debug overlay or `placeholder_in_prod=True`).
- `{% slot_items "slot.name" as items %}` — Returns visible `MenuItem` / `Action` items as `ResolvedItem` objects.
- `{% slot_menu "slot.name" as menu %}` — Returns a resolved menu tree with `MenuGroup` containers merged and empty groups pruned.
- `{% slot_data "slot.name" as items %}` — Returns zero or more `ResolvedDataItem` objects from typed providers; the host template renders their `.value` objects.

For a data slot, declare `kinds={DataProviderContribution}` and `data_type=YourHostType`. This makes a type contract explicit instead of accepting arbitrary dictionaries.
