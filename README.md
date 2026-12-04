# djslots

**WordPress-like UI extensibility slots for Django applications.**

`djslots` lets a host Django application declare named UI extension points (*slots*) in its templates while allowing independent Django apps added to `INSTALLED_APPS` to contribute navigation items, action buttons, and template/callable panels — **with zero host template edits**.

## Key Properties (V1)

- **Protocol-only:** No CSS, no component library, no theme lock-in. The host owns all markup.
- **Installed means active:** Presence in `INSTALLED_APPS` activates contributions. No database tables, no runtime toggles.
- **Immutable frozen registry:** `slots.py` and `ui.py` are autodiscovered at startup and frozen into a thread-safe `Snapshot`.
- **Strategy B rendering:** Uses `get_template(...).template.render(context)` inside `context.push(extra)` so context processors run **once per page** and variables never leak.
- **Failure isolation:** In `STRICT=False` (default in prod), a failing contribution logs an error, emits `contribution_failed`, and renders `""` (or an error box in `DEBUG=True`).
- **System checks & tooling:** `manage.py check_slots`, `manage.py list_slots`, `manage.py export_slot_catalog`, DEBUG HTML-comment overlay (`?slots=1`), and `/__djslots__/` inspector.

## Quickstart

1. Add `"djslots"` to `INSTALLED_APPS` (ensure `django.template.context_processors.request` is enabled).
2. Declare a slot in `your_host_app/slots.py`:
   ```python
   from djslots import SlotSpec, declare

   declare(SlotSpec(name="crm.customer.detail.sidebar", description="Customer sidebar panels"))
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
           template="billing/balance_panel.html",
           weight=100,
       )
   )
   ```

## When NOT to Use `djslots`

- If you only have one monolithic app and never plan to add/remove independent UI plugins, plain `{% include %}` is simpler.
- If you need runtime end-user drag-and-drop dashboard customization stored in a database, `djslots` V1 is intentionally static-per-boot (`INSTALLED_APPS`).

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
