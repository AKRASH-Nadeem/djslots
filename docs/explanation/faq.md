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

## Can `context_fn` execute Django ORM database queries?

Yes. `context_fn` runs inside the active request cycle and can execute read-only ORM queries (`SELECT`, `.count()`, `.aggregate()`, `list(...)`). Evaluate QuerySets eagerly inside `context_fn` rather than returning lazy QuerySets to templates so `djslots` can count queries accurately in `_QueryCounter` and isolate `DatabaseError` inside the failure boundary. On PostgreSQL inside `transaction.atomic()`, wrap fallible queries in an inner `with transaction.atomic():` savepoint. For row-level slots inside a `{% for %}` loop, prefetch data in the host view so contributions run **0 queries** per row.

## What happens when a contribution raises an exception or exceeds query budgets?

In `STRICT=False` (the default when `DEBUG=False`), exceptions in `context_fn`, `SlotSpec.validator`, or template rendering are caught inside the per-item/per-contribution boundary, logged, emitted on `contribution_failed`, and degraded gracefully—keeping the rest of the page and sibling contributions intact. Use `assert_contribution_contract(..., max_queries=0)` in tests to catch lazy queries early.

## How do multiple versions of the same slot coexist during gradual migration?

Declare multiple `SlotSpec` objects with the same `name` and distinct integer `version` values (for example, `version=1` marked `Stability.DEPRECATED` and `version=2` marked `Stability.STABLE`). Legacy templates pin `{% slot "name" version=1 %}` while migrated pages use `{% slot "name" version=2 %}` (or omit `version` to use the highest `STABLE` version). Plugins can support both simultaneously with `version=">=1, <=2"` and branch on `ctx.slot_version`.

## Should I use `SlotSpec.version` for A/B testing?

No. `SlotSpec.version` is a **boot-time structural compatibility contract** (template variables, `validator`, `render_mode`), whereas A/B testing is a **runtime user-bucketing and conversion-analytics** concern. Keep A/B experiments separate: use `Contribution.feature` for rollouts and kill switches (`django-waffle`, `django-flags`, `django-constance`, `OpenFeature`), and use `Contribution.visible` or a lazy HTMX endpoint for A/B experiments (such as `PostHog` or `GrowthBook`) so unauthorized users never log biased experiment exposures.
