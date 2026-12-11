# Architecture & rendering engine

## Static-per-boot startup lifecycle

At `DjslotsConfig.ready()`, `djslots` executes a deterministic startup pipeline:

```mermaid
flowchart LR
    A["conf.reload_conf()"] --> B["autodiscover_modules('slots')"]
    B --> C["autodiscover_modules('ui')"]
    C --> D["RegistryBuilder.freeze()"]
    D --> E["Immutable Snapshot ((name, version) slots & by_slot, default_versions, aliases)"]
```

1. **Zero settings overhead on the hot path:** `conf.reload_conf()` resolves `settings.DJSLOTS` into module-level constants once at boot.
2. **Thread-safe & async-safe:** `Snapshot` stores frozen `MappingProxyType` mappings keyed by `(name, version)` and pre-sorted tuples (`(weight, id)`), plus `default_versions` for $O(1)$ unpinned lookups. Per-request state (`perm_memo`, `feature_memo`, `render_counts`, `alias_warned`, `overlay_script_injected`) lives on `request._djslots`—no thread-locals. `DebugRenderEvent.slot_version` tags telemetry per version.
3. **Immutable after boot:** Calling `declare()` or `contribute()` after `freeze()` raises `RegistryFrozenError`.

## Request-to-SQL execution & telemetry sequence

```mermaid
sequenceDiagram
    autonumber
    participant View as Host View (prefetch_related)
    participant Tag as "{% slot %}" Tag
    participant Vis as Visibility Pipeline
    participant CtxFn as "context_fn(ctx) + ORM"
    participant Val as "SlotSpec.validator"
    participant Tpl as "Template (Context.push)"
    participant Insp as "/__djslots__/ Ring Buffer"

    View->>Tag: Render page with prefetched objects
    Tag->>Vis: Check models -> feature -> permissions -> visible
    alt Hidden
        Vis-->>Insp: Record hidden (REASON)
    else Visible
        Vis->>CtxFn: Run context_fn inside _QueryCounter
        CtxFn-->>Val: Return dict or list[dict]
        Val->>Tpl: Push payload + slot_ctx + is_placeholder=False
        Tpl-->>Tag: Return rendered HTML
        Tag-->>Insp: Record duration_ms, queries, render_seq
    end
```

## Strategy B rendering (`context.push`)

Instead of calling `render_to_string(..., request=request)` per contribution (which re-runs every Django context processor per contribution) or `context.new(...)` (which drops `request` and template processor variables), `djslots` uses **Strategy B**:

- `tpl = get_template(effective_template).template`
- `with template_context.push(pushed): tpl.render(template_context)`

Context processors run **once per page**, and variables returned by `context_fn` are popped automatically when the `with` block exits—so they never leak into sibling contributions or the rest of the host template.

## Choosing `RenderMode` and query strategy

```mermaid
flowchart TD
    Q1{"Does one host wrapper own the outer HTML (e.g. ul, btn-group)?"}
    Q1 -->|Yes| AGG["RenderMode.AGGREGATE (allow_custom_template=False)"]
    Q1 -->|No| Q2{"Does the template loop over items per contribution?"}
    Q2 -->|Yes| LIST["RenderMode.LIST (validator checks whole list)"]
    Q2 -->|No| ITEM["RenderMode.ITEM (single dict or batch list)"]
    ITEM --> Q3{"Is the slot inside a template loop?"}
    Q3 -->|Yes| PRE["Prefetch in host view (0 queries per row)"]
    Q3 -->|No| EAGER["Run eager read-only ORM query in context_fn"]
```

## Slot lifecycle & placeholder state machines

```mermaid
stateDiagram-v2
    [*] --> EXPERIMENTAL_v1: "Stability.EXPERIMENTAL (version=1, W030 without opt-in)"
    EXPERIMENTAL_v1 --> STABLE_v1: "Stability.STABLE (version=1)"
    STABLE_v1 --> CONCURRENT: "Declare version=2 alongside version=1"
    state CONCURRENT {
        v1: "version=1 (STABLE or DEPRECATED, W020)"
        v2: "version=2 (STABLE, default_versions target)"
        v3: "version=3 (EXPERIMENTAL, opt-in via version=3)"
    }
    CONCURRENT --> [*]: "Retire v1 after apps migrate to v2"
```

```mermaid
stateDiagram-v2
    [*] --> EvaluateVisible: "Evaluate visible contributions"
    EvaluateVisible --> RenderReal: "At least 1 item rendered"
    EvaluateVisible --> CheckEmpty: "0 items (empty slot or context_fn -> [])"
    CheckEmpty --> RenderPlaceholder: "is_placeholder=True (?slots=1 or placeholder_in_prod=True)"
    CheckEmpty --> RenderNothing: "Placeholder unset or prod-disabled"
```

## Failure isolation boundaries

Every contribution (and every batch item in `ITEM`/`AGGREGATE` modes) renders inside a failure boundary:

- **`STRICT=True` (default in `DEBUG=True`):** Exceptions propagate immediately so bugs are caught during development and testing.
- **`STRICT=False` (default in `DEBUG=False`):** Exceptions are caught, logged with structured metadata, emitted via `contribution_failed`, and replaced by `""` in production (or a red `.djslots-error` box in `DEBUG=True`), ensuring one broken plugin never crashes the entire page.
