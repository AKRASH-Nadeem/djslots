# djslots

[![CI](https://github.com/AKRASH-Nadeem/djslots/actions/workflows/ci.yml/badge.svg)](https://github.com/AKRASH-Nadeem/djslots/actions/workflows/ci.yml)
[![PyPI version](https://img.shields.io/pypi/v/djslots.svg)](https://pypi.org/project/djslots/)
[![Python versions](https://img.shields.io/pypi/pyversions/djslots.svg)](https://pypi.org/project/djslots/)
[![Django versions](https://img.shields.io/badge/django-5.2%20%7C%206.0%20%7C%206.1-0c4b33.svg)](https://www.djangoproject.com/)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

**WordPress-like UI extensibility slots for Django applications.**

`djslots` lets a host Django application declare named UI extension points (*slots*) in its templates while allowing independent Django apps added to `INSTALLED_APPS` to contribute navigation items, action buttons, and template/callable panels — **with zero host template edits**.

Supports **Django 5.2+** and **Django 6.0+** (including `{% partialdef %}` `#partial` addressing).

## Key Properties

- **Protocol-only:** No CSS, no component library, no theme lock-in. The host owns all markup.
- **Installed means active:** Presence in `INSTALLED_APPS` activates contributions. No database tables, no runtime toggles.
- **Immutable frozen registry:** `slots.py` and `ui.py` are autodiscovered at startup and frozen into a thread-safe `Snapshot` (including immutable `SlotSpec.meta`).
- **Strategy B rendering:** Uses `get_template(...).template.render(context)` inside `context.push(extra)` so context processors run **once per page** and variables never leak. Supports Django 6.0+ `#partial` template syntax as well as standard templates and `CallableContribution` for Django 5.2+.
- **Pluggable visibility hooks:** Supports `permissions=` (with `user._perm_cache` O(1) fast path and custom `PERMISSION_CHECKER` hook), `feature=` (with memoized `FEATURE_CHECKER` hook), `models=`, and `visible=` predicates.
- **Placeholder UI elements:** `SlotSpec.placeholder` (template path, `#partial`, or `Callable[[SlotContext], SafeString]`) and `{% slot "..." placeholder="..." %}` render ghost placeholders when a slot has `0` visible contributions during `?slots=1` overlay inspection (or in production when `placeholder_in_prod=True`).
- **Failure isolation:** In `STRICT=False` (default in prod), a failing contribution logs an error, emits `contribution_failed`, and renders `""` (or an error box in `DEBUG=True`).
- **System checks & tooling:** `manage.py check_slots`, `manage.py list_slots`, `manage.py export_slot_catalog`, `/__djslots__/` inspector, and an interactive DEBUG overlay (`?slots=1` / `?slots=0`).

## Quickstart

1. Add `"djslots"` to `INSTALLED_APPS` (ensure `django.template.context_processors.request` is enabled).
2. Declare a slot in `your_host_app/slots.py`:
   ```python
   from djslots import SlotSpec, declare

   declare(
       SlotSpec(
           name="crm.customer.detail.sidebar",
           description="Customer sidebar panels",
           placeholder="crm/slots/panel_placeholder.html",  # optional ghost placeholder
           meta={"accepts": "panel"},
       )
   )
   ```
3. Render the slot in a host template:
   ```django
   {% load djslots %}
   {% slot "crm.customer.detail.sidebar" object=customer %}
   ```
4. Contribute from any installed app's `ui.py`:
   ```python
   from djslots import TemplateContribution, contribute

   contribute(
       TemplateContribution(
           id="billing.customer_balance",
           slot="crm.customer.detail.sidebar",
           template="billing/balance_panel.html",  # or "billing/partials.html#balance" on Django 6.0+
           permissions=("billing.view_invoice",),
           feature="billing_addon",
           weight=100,
       )
   )
   ```

## Configuration (`DJSLOTS` in `settings.py`)

```python
DJSLOTS = {
    "DEBUG_OVERLAY": DEBUG,  # Enable ?slots=1 overlay in DEBUG
    "STRICT": False,         # Raise instead of isolating failing contributions/placeholders
    "PERMISSION_CHECKER": "myapp.slots_hooks.has_permission",  # Optional dotted path or callable
    "FEATURE_CHECKER": "myapp.slots_hooks.is_feature_enabled", # Optional dotted path or callable
}
```

## Debug Overlay (`?slots=1` / `?slots=0`)

Append `?slots=1` to any page when `DEBUG=True` (and `DEBUG_OVERLAY=True`) to enable the persistent overlay cookie (`?slots=0` disables it):

- **Viewport-accurate geometry:** Capture-phase scroll sync with `rAF` coalescing, ancestor `overflow` clipping, hidden-ancestor suppression, and `data-djslots-section` container highlighting.
- **Color coding:** Blue (`#0ea5e9`) for populated slots, purple (`#6366f1`) for empty slots and rendered ghost placeholders.
- **Interactive popover:** Hover or focus any slot label pill to inspect the full untruncated slot name, visible/registered counts, placeholder status, and contribution IDs, or click the pill to copy the slot name.
- **HTMX & CSP friendly:** Re-discovers slots on `htmx:afterSwap` without re-injecting `overlay.js`, and attaches `request.csp_nonce` when present.

## When NOT to Use `djslots`

- If you only have one monolithic app and never plan to add/remove independent UI plugins, plain `{% include %}` is simpler.
- If you need runtime end-user drag-and-drop dashboard customization stored in a database, `djslots` is intentionally static-per-boot (`INSTALLED_APPS`).

## Development

```bash
uv venv --python 3.13
uv pip install -e ".[dev]"
.venv/bin/pytest
.venv/bin/ruff check src tests example_project benchmarks
.venv/bin/mypy src
```

Try the ISP CRM example project:

```bash
.venv/bin/python example_project/manage.py check_slots
.venv/bin/python example_project/manage.py list_slots
.venv/bin/python example_project/manage.py runserver
```

## Contributing & Security

- Contributions are welcome! See [CONTRIBUTING.md](CONTRIBUTING.md) for local setup, testing, and PR guidelines, and [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).
- For security reports, please read [SECURITY.md](SECURITY.md).
