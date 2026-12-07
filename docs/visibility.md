# Visibility & Failure Isolation

Every contribution supports four visibility gates evaluated in order:

1. **`permissions=`**: Tuple of Django permission strings (e.g. `("billing.view_invoice",)`). Uses `user._perm_cache` for an O(1) fast path or delegates to `DJSLOTS["PERMISSION_CHECKER"]`.
2. **`feature=`**: Feature flag key checked via `DJSLOTS["FEATURE_CHECKER"]` (memoized per request).
3. **`models=`**: Restricts visibility based on the `object` passed to the slot.
4. **`visible=`**: Callable `(VisibilityContext) -> bool` for custom request/object logic.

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
