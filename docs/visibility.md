# Visibility & Failure Isolation

Every contribution supports four visibility gates evaluated cheapest-first in this order:

1. **`models=`**: Restricts visibility based on the `object` passed to the slot.
2. **`feature=`**: Feature flag key checked via `DJSLOTS["FEATURE_CHECKER"]`.
3. **`permissions=`**: Tuple of Django permission strings (e.g. `("billing.view_invoice",)`). Uses Django's populated user permission cache where available, then memoizes default permission checks per request.
4. **`visible=`**: Callable `(SlotContext) -> bool` for custom request/object logic.

Custom permission and feature checkers receive the full `SlotContext`, so their answers may depend on the current object or other slot kwargs. They are evaluated for each contribution context and are not memoized across a request. Keep them inexpensive; batch any required object data before rendering. Django's built-in permission result is still reused when its user permission cache is already populated.

`models` is a tuple of Django model labels such as `("billing.invoice",)`. It is a type gate for a supplied `object`, not an authorization check. `visible` is the final custom predicate and should be a cheap, deterministic read of prepared request/object state.

## Configuration (`DJSLOTS` in `settings.py`)

```python
DJSLOTS = {
    "DEBUG_OVERLAY": DEBUG,
    "STRICT": False,
    "PERMISSION_CHECKER": "myapp.slots_hooks.has_permission",
    "FEATURE_CHECKER": "myapp.slots_hooks.is_feature_enabled",
    "MAX_SLOT_RENDERS_PER_REQUEST": 50,
}
```

## Authorization vs. Presentation

Visibility gates control **UI presentation only** ("hiding is not authorizing"). Always enforce authorization in your Django views with `@permission_required`, `LoginRequiredMixin`, or object-level checks.

## Failure Isolation in Action

When `STRICT=False`, a failing contribution (such as `monitoring.broken_widget` in `example_project`) never crashes the host page—it logs the exception, emits `contribution_failed`, and renders an isolated error box in `DEBUG=True` (or `""` in production):

![Failure isolation walkthrough showing monitoring.broken_widget isolated in ?slots=1 and /__djslots__/](assets/demo-failure-isolation.gif)

The example is opt-in: open `/?demo_failure=1` to trigger the simulated backend error. The healthy dashboard is the default. Set `DJSLOTS["STRICT"] = True` to make the same failure propagate during local development or CI.
