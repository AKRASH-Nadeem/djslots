# Frequently asked questions

## Why is the registry static per boot instead of stored in database tables?

Freezing the registry into an immutable `Snapshot` at `AppConfig.ready()` guarantees:

- **Zero framework SQL queries** on every page render.
- **Zero migrations** so you can adopt or remove `djslots` without touching your database schema.
- **Startup CI verification** (`manage.py check_slots`) because every slot, template, permission, and contract version is known at boot.

If end users need to drag and drop widgets at runtime, use a DB-backed layout model instead.

## Why does `RenderMode` live on `SlotSpec` instead of `Contribution`?

In Django's `Context.push()`, a `list[dict]` returned by `context_fn` could mean either "loop and render one template per item" (`ITEM` batching) or "pass the whole list to a template `{% for %}` loop" (`LIST` / `AGGREGATE`). Placing `render_mode` strictly on `SlotSpec` eliminates ambiguity and guarantees `SlotSpec.validator` always receives the exact expected type (`dict` vs. `list[dict]`).

## Why use positive integers (`1, 2, 3`) instead of SemVer strings for `SlotSpec.version`?

Dotted version strings introduce operator ambiguities (`"=1"` vs `"1.0"`, `">1"` vs `"1.2"`, PEP 440 pre-release quirks, and `float` truncation). Positive integers make every operator (`=`, `==`, `!=`, `>`, `>=`, `<`, `<=`) exact and allow `djslots` to mathematically prove at startup that compound ranges like `">=1, <4, !=2"` are non-empty and free of contradictions.

## Why must every `SlotSpec` provide a `template`?

Requiring a non-empty `SlotSpec.template` guarantees every slot has a valid fallback and placeholder template, eliminates missing-template `E005` errors, and removes all `SafeString` HTML-in-Python rendering paths. Open slots (`allow_custom_template=True`) simply supply a minimal default or ghost template while still allowing plugins to pass custom `Contribution.template` overrides.

## How do `djslots` and `django-cotton` / `django-components` work together?

They solve orthogonal problems: `django-cotton` and `django-components` help you build reusable UI components, while `djslots` decides *which* installed apps render into a host page's extension points. A `Contribution` template can render any `<c-... />` or `{% component %}` tag.

## What happens when a contribution raises an exception or exceeds query budgets?

In `STRICT=False` (the default when `DEBUG=False`), exceptions in `context_fn`, `SlotSpec.validator`, or template rendering are caught inside the per-item/per-contribution boundary, logged, emitted on `contribution_failed`, and degraded gracefully—keeping the rest of the page and sibling contributions intact. Use `assert_contribution_contract(..., max_queries=0)` in tests to catch lazy queries early.
