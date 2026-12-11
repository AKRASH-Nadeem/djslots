# Architecture & rendering engine

## Static-per-boot startup lifecycle

At `DjslotsConfig.ready()`, `djslots` executes a deterministic startup pipeline:

```mermaid
flowchart LR
    A["conf.reload_conf()"] --> B["autodiscover_modules('slots')"]
    B --> C["autodiscover_modules('ui')"]
    C --> D["RegistryBuilder.freeze()"]
    D --> E["Immutable Snapshot (by_slot, slots, aliases)"]
```

1. **Zero settings overhead on the hot path:** `conf.reload_conf()` resolves `settings.DJSLOTS` into module-level constants once at boot.
2. **Thread-safe & async-safe:** `Snapshot` stores frozen `MappingProxyType` mappings and pre-sorted tuples (`(weight, id)`). Per-request state (`perm_memo`, `feature_memo`, `render_counts`, `alias_warned`, `overlay_script_injected`) lives on `request._djslots`—no thread-locals.
3. **Immutable after boot:** Calling `declare()` or `contribute()` after `freeze()` raises `RegistryFrozenError`.

## Strategy B rendering (`context.push`)

Instead of calling `render_to_string(..., request=request)` per contribution (which re-runs every Django context processor per contribution) or `context.new(...)` (which drops `request` and template processor variables), `djslots` uses **Strategy B**:

- `tpl = get_template(effective_template).template`
- `with template_context.push(pushed): tpl.render(template_context)`

Context processors run **once per page**, and variables returned by `context_fn` are popped automatically when the `with` block exits—so they never leak into sibling contributions or the rest of the host template.

## Cheapest-first visibility pipeline

```mermaid
flowchart TD
    M["_check_models (in-memory _meta.label_lower)"] -->|pass| F["_check_feature (request-memoized)"]
    F -->|pass| P["_check_permissions (_perm_cache O(1) fast path)"]
    P -->|pass| V["contribution.visible(ctx)"]
    V -->|True| R["Render contribution"]
```

If any gate fails, `djslots` short-circuits immediately without executing custom predicates or database queries.

## Failure isolation boundaries

Every contribution (and every batch item in `ITEM`/`AGGREGATE` modes) renders inside a failure boundary:

- **`STRICT=True` (default in `DEBUG=True`):** Exceptions propagate immediately so bugs are caught during development and testing.
- **`STRICT=False` (default in `DEBUG=False`):** Exceptions are caught, logged with structured metadata, emitted via `contribution_failed`, and replaced by `""` in production (or a red `.djslots-error` box in `DEBUG=True`), ensuring one broken plugin never crashes the entire page.
