# Comparison with Alternatives

`djslots` solves a specific problem: **decoupling host templates from independent apps in `INSTALLED_APPS`**. Here is how it compares to common Django patterns.

| Approach | Host template edits to add an app? | Startup validation (`check_slots`)? | Permission / feature gating? | CSS / markup lock-in? | Best for |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **`djslots`** | **No** | **Yes** | **Built-in** | **None** | Multi-app platforms, modular monoliths, SaaS cores |
| **`{% include %}` / inheritance** | Yes | No | Manual `{% if %}` | None | Single monolithic apps with fixed features |
| **Django 6.0 Template Partials** | Yes | No | Manual `{% if %}` | None | Named fragments reused within templates or rendered on their own |
| **Template overrides** | No (fragile) | No | Manual | None | Replacing a single third-party template wholesale |
| **`django-components` / `django-cotton`** | Yes | N/A (widgets) | Manual | Component-scoped | Reusable UI design systems & widgets |
| **Custom template tags / signals** | No (ad-hoc) | No | Roll-your-own | Roll-your-own | One-off hooks without a shared contract |

## When `djslots` Is the Right Tool

- You have **2+ independent apps** that need to inject panels, buttons, or menu items into shared host screens.
- You want **startup checks** (`manage.py check_slots`) to catch typos, missing slots, or incompatible plugin versions in CI.
- You want **full ownership of HTML/CSS** (works equally well with plain Django templates, Tailwind, Bootstrap, HTMX, or `django-cotton` inside contributions).

## When to Use Something Else

- **Single monolithic app:** Plain `{% include %}` and template inheritance are simpler.
- **Reuse a fragment:** Use [Django Template Partials](https://docs.djangoproject.com/en/6.0/ref/templates/language/#template-partials) when the template author chooses where to render the fragment. Use `djslots` when installed apps register which fragments appear in a host-defined slot. A slot contribution can itself render a named partial.
- **Database-backed runtime dashboards:** `djslots` freezes its registry at `AppConfig.ready()` (static per boot). If end users drag-and-drop widgets stored in DB tables, use a DB-backed layout model.
- **Reusable UI components:** `djslots` can render `django-components` or `django-cotton` templates through a `TemplateContribution`. See the [Django Cotton recipe](recipes.md#render-a-django-cotton-component-in-a-slot).
