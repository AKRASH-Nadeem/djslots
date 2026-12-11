# Security & trust model

## Trust model

`djslots` plugins are **not sandboxed**. Contributions and slots execute arbitrary Python in your Django process inside:

- `Contribution.context_fn`
- `Contribution.visible` predicates
- `SlotSpec.validator` functions
- `SlotSpec.placeholder` callables
- `DJSLOTS["PERMISSION_CHECKER"]` and `DJSLOTS["FEATURE_CHECKER"]` hooks

Only install trusted Django apps in `INSTALLED_APPS`.

## Authorization vs. presentation

Visibility gates (`permissions=`, `feature=`, `models=`, `visible=`) control **UI presentation only** ("hiding is not authorizing"). Always enforce authorization on the underlying Django views and endpoints using `@permission_required`, `LoginRequiredMixin`, or object-level checks.

## Built-in protections

- **100% DTL-only rendering (zero HTML-in-Python):** Every `SlotSpec.template` and `Contribution.template` loads templates from files (or `#partial_name` blocks on Django `>= 6.0`) via Django's `get_template`. There are no `SafeString` callable contributions and no template-from-string / DB template loaders, so Django's auto-escaping applies uniformly everywhere.
- **No context shadowing:** `SlotSpec.__post_init__` forbids `items_key` from using `"slot_ctx"` or `"is_placeholder"`, and `djslots` pushes those reserved keys after unpacking contribution dictionaries so plugins cannot spoof `is_placeholder` or overwrite `slot_ctx`.
- **CSP & XSS-safe DEBUG overlay:** In `DEBUG=False` or `DEBUG_OVERLAY=False`, `djslots` emits zero overlay markup or comments. In `DEBUG=True`, `overlay.js` honors `request.csp_nonce` on its `<script>` tag and constructs `#djslots-popover` strictly via DOM APIs and `textContent` (never `innerHTML`).
