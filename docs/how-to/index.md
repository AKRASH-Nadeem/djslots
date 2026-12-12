# How-To Guides

Practical, goal-oriented guides for applying `djslots` patterns in production Django applications:

- [Migrating an existing app](migrating-existing-app.md) — Replace `{% include %}` chains and coupled navbars with slots.
- [Template policies and render modes](template-policies-and-modes.md) — Configure `allow_custom_template`, `RenderMode` (`ITEM`, `LIST`, `AGGREGATE`), data placeholders, and `{% slot ... template="..." %}` variants.
- [Batching and context validation](batching-and-validation.md) — Return `list[dict]` batches and enforce schemas with `SlotSpec.validator`.
- [Database queries and performance](database-queries-and-performance.md) — Run read-only ORM queries in `context_fn`, avoid N+1 loops with `prefetch_related`, handle `0`-row fallbacks, and enforce query budgets.
- [Permissions, features, and visibility](permissions-features-and-visibility.md) — Gate slots with `models`, `feature`, `permissions`, and `visible`, and debug hidden reasons.
- [Contract versioning and lifecycle](versioning-and-lifecycle.md) — Declare concurrent slot versions, pin `{% slot version=... %}`, use operator ranges, adapt via `ctx.slot_version`, and manage experimental/deprecated slots.
- [Partials, Cotton, Components, and HTMX](integrations.md) — Integrate Django 6.0 template partials, `django-cotton`, `django-components`, HTMX, and CSP nonces.
- [Django forms and UI utilities](django-forms-and-ui-utilities.md) — Use `ModelForm`, `FormSet`, `form.media`, `{% csrf_token %}`, `messages`, `Paginator`, `humanize`, and `i18n` inside slots.
- [Testing and debugging slots](testing-and-debugging.md) — Write unit tests with `djslots.testing`, inspect queries, and use the DEBUG overlay and `/__djslots__/`.
