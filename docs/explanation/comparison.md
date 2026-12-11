# Comparison with alternatives

`djslots` solves a specific architectural problem: **decoupling host templates from independent apps in `INSTALLED_APPS`**.

## Comparison matrix

| Tool / Pattern | Host template edits to add an app? | Startup validation (`check_slots`)? | Permission / feature gating? | Contract versioning & deprecation? | Best for |
|---|---|---|---|---|---|
| **`djslots`** | **No** | **Yes** | **Built-in (memoized)** | **Yes (`version`, `W020`, `W030`)** | Multi-app platforms, modular monoliths, SaaS cores |
| **`{% include %}` / `{% extends %}`** | Yes | No | Manual `{% if %}` | No | Single monolithic apps with fixed features |
| **Django 6.0 Template Partials** | Yes | No | Manual `{% if %}` | No | Reusing fragments within templates or HTMX responses |
| **Template overrides** | No (fragile) | No | Manual | No | Replacing a single third-party template wholesale |
| **`django-components`** | Yes | N/A (widgets) | Manual | No | Stateful UI components with bundled JS/CSS assets |
| **`django-cotton`** | Yes | N/A (widgets) | Manual | No | HTML-first UI design systems & Tailwind/HTMX kits |
| **`django-pluggy` / `djp`** | Backend hooks | App-specific | Manual | Entry-point based | Pip-installable backend plugins (URLs, middleware, settings) |
| **Wagtail Hooks** | No (CMS admin) | Wagtail-only | Manual | Wagtail-only | Extending the Wagtail CMS admin UI |
| **DB-backed dashboard layouts** | No | Runtime DB | Per-row ACLs | Schema migrations | End-user drag-and-drop customizable dashboards |

## Detailed comparisons

### vs. Django built-ins (`{% include %}`, `{% extends %}`, Template Partials, Signals, Admin)

- **`{% include %}` and `{% extends %}`** require the host template to know every optional app at authoring time (`{% if "billing" in INSTALLED_APPS %}`). `djslots` inverts that dependency: the host declares a slot once, and optional apps register into it.
- **Django 6.0 Template Partials (`{% partialdef %}`)** solve fragment reuse *within* templates or views. They complement `djslots`: a `Contribution` or `SlotSpec` can target `"app/file.html#partial_name"` directly on Django `>= 6.0`.
- **Custom template tags / Django Signals** can approximate ad-hoc hooks, but lack `SlotSpec` contracts, `RenderMode`s, `SlotSpec.validator`, contract versioning, `check_slots`, and the DEBUG overlay.
- **`django.contrib.admin`** is built specifically for model CRUD admin sites; `djslots` works in any customer-facing or internal Django template.

### vs. Third-party Django UI & plugin packages

- **`django-cotton` and `django-components`** are **UI component libraries** (how a card, modal, or button is composed), whereas `djslots` is a **UI extension-point registry** (which installed apps appear in a shared sidebar, toolbar, or menu). You can freely render `<c-... />` Cotton components or `{% component %}` tags *inside* a `djslots` template.
- **`django-pluggy` / `djp`** excels at **application-level Python hooks** (auto-discovering `urls.py`, middleware, or settings from pip packages via entry points), whereas `djslots` focuses on **template-level UI slots** with Strategy B `Context.push()`, permission/feature memoization, and per-slot contract versioning.
- **DB-backed dashboard builders** store user-customized layouts in database tables. `djslots` intentionally stores zero database tables and freezes its `Snapshot` at startup for predictable, zero-query rendering.
