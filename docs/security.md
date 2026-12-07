# Security

## Trust Model

`djslots` plugins are **not sandboxed**. Contributions and callable placeholders execute arbitrary Python in your Django process inside:

- `context_fn`
- `visible` predicates
- `PERMISSION_CHECKER` / `FEATURE_CHECKER` hooks
- `CallableContribution.render`
- Callable `SlotSpec.placeholder`

**Only install trusted Django apps in `INSTALLED_APPS`.**

## Built-in Protections

- **No template-from-string / DB templates:** `TemplateContribution` and template `placeholder` strings load templates from files (or `#partial` blocks on Django >= 6.0) via Django's `get_template`.
- **`SafeString` enforcement:** `CallableContribution.render` and callable `SlotSpec.placeholder` must return `SafeString`. Returning a plain `str` raises `TypeError` when `DEBUG=True` and is HTML-escaped + logged when `DEBUG=False`.
- **`Action.href` scheme validation:** Only `/`, `http://`, and `https://` URLs are accepted; `javascript:` and `data:` URIs are rejected.
- **CSP & XSS-safe DEBUG overlay:** Emits zero output when `DEBUG=False` or `DEBUG_OVERLAY=False`. In `DEBUG=True`, `overlay.js` honors `request.csp_nonce` and builds `#djslots-popover` with DOM nodes and `textContent` (no `innerHTML`).

See [SECURITY.md](https://github.com/AKRASH-Nadeem/djslots/blob/main/SECURITY.md) for reporting vulnerabilities.
