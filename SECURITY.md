# Security Policy

## Trust Model

`djslots` plugins are **not sandboxed**. Contributions, slot validators, and callable placeholders execute arbitrary Python in your Django process (inside `context_fn`, `SlotSpec.validator`, `visible` predicates, `PERMISSION_CHECKER` / `FEATURE_CHECKER` hooks, and callable `SlotSpec.placeholder`). Only install trusted Django apps in `INSTALLED_APPS`.

## Authorization vs Presentation

- `permissions=`, `feature=`, and `visible=` on contributions control **UI presentation only** ("hiding is not authorizing").
- Always protect the underlying Django views with `@permission_required`, `LoginRequiredMixin`, or object-level authorization checks.

## Built-in Protections

- **No template-from-string / DB templates:** `SlotSpec.template`, `Contribution.template`, and template `placeholder` strings load templates from files (or `#partial` blocks on Django >= 6.0) via Django's `get_template`.
- **Callable `placeholder` output:** Must return `SafeString`. In `DEBUG=True`, returning a plain `str` raises `TypeError`; in `DEBUG=False`, it is HTML-escaped and logged.
- **CSP & XSS-safe DEBUG overlay:** Emits zero output (not even HTML comments) when `DEBUG=False` or `DEBUG_OVERLAY=False`. In `DEBUG=True`, `overlay.js` honors `request.csp_nonce` and builds `#djslots-popover` using DOM nodes and `textContent` only (no `innerHTML`).
