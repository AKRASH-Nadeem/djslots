# Concepts & Lifecycle

## Discovery Lifecycle

At Django startup (`DjslotsConfig.ready()`):

1. `conf.reload_conf()` resolves `settings.DJSLOTS` into module-level constants so hot-path rendering never touches `django.conf.settings`.
2. `djslots` autodiscovers `<app>.slots` (customizable via `SLOTS_MODULE_NAME`) and `<app>.ui` (customizable via `UI_MODULE_NAME`) across `INSTALLED_APPS`.
3. Collected declarations and contributions are validated and frozen into an immutable, thread-safe `Snapshot`.

## Registry Freezing

Once `Snapshot` is frozen at startup, calling `declare()` or `contribute()` raises `RegistryFrozenError`. There are no database tables and no runtime registration mutations.

## Slot Naming

Use dotted hierarchical names scoped by domain and location, for example:

- `crm.nav.main`
- `crm.customer.detail.sidebar`
- `crm.customer.detail.actions`

Contribution IDs follow `<app_label>.<identifier>` (e.g., `billing.customer_balance`).

## Data vs. Rendering Contributions

`djslots` separates **rendering contributions** from **data contributions**:

- **Rendering contributions** (`TemplateContribution`, `CallableContribution`) are rendered directly by `{% slot "name" ... %}`.
- **Data contributions** (`MenuGroup`, `MenuItem`, `Action`) are returned as structured `ResolvedItem` objects by `{% slot_items "name" ... %}` and `{% slot_menu "name" ... %}` so the host template owns all markup and CSS classes.

## Context Resolution

- `TemplateContribution` uses Strategy B rendering: `get_template(...).template.render(context)` inside `context.push(extra)`.
- Context processors run **once per page** (never re-run per contribution), and `extra` variables from `context_fn` never leak outside the contribution.
- `SlotContext` exposes `request`, `kwargs` passed to `{% slot %}`, and `template_context`.
