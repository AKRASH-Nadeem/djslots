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
- **`Action.href` validation:** Same-origin relative paths and explicit HTTP(S) URLs with a host are accepted. Protocol-relative URLs (`//host/path`), backslashes, surrounding whitespace, control characters, and other schemes such as `javascript:` and `data:` are rejected. Contributions are trusted code; this validation is defense in depth, not a substitute for reviewing app code.
- **CSP & XSS-safe DEBUG overlay:** Emits zero output when `DEBUG=False` or `DEBUG_OVERLAY=False`. In `DEBUG=True`, `overlay.js` honors `request.csp_nonce` and builds `#djslots-popover` with DOM nodes and `textContent` (no `innerHTML`).

Failure isolation catches exceptions from individual rendered contributions. It does not isolate CPU time, memory use, database access, or other process state; a contribution runs with the same privileges as the host Django process.

See [SECURITY.md](https://github.com/AKRASH-Nadeem/djslots/blob/main/SECURITY.md) for reporting vulnerabilities.
