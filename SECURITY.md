# Security Policy

## Trust Model

`djslots` plugins are **not sandboxed**. Contributions execute arbitrary Python in your Django process (inside `context_fn`, `visible` predicates, and `CallableContribution.render`). Only install trusted Django apps in `INSTALLED_APPS`.

## Authorization vs Presentation

- `permissions=` and `visible=` on contributions control **UI presentation only** ("hiding is not authorizing").
- Always protect the underlying Django views with `@permission_required`, `LoginRequiredMixin`, or object-level authorization checks.

## Built-in Protections

- **No template-from-string / DB templates:** `TemplateContribution` loads templates from files via Django's `get_template`.
- **`CallableContribution` output:** Must return `SafeString`. In `DEBUG=True`, returning a plain `str` raises `TypeError`; in `DEBUG=False`, it is HTML-escaped and logged.
- **`Action.href` validation:** Only `/`, `http://`, and `https://` URLs are accepted; `javascript:` and `data:` URIs are rejected.
- **DEBUG overlay:** Emits zero output (not even HTML comments) when `DEBUG=False`.
