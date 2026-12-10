# Example project tour

Run from the repository root:

```bash
python -m pip install -e '.[dev]'
python example_project/manage.py migrate
python example_project/manage.py check
python example_project/manage.py check_slots
python example_project/manage.py runserver
```

Open `http://127.0.0.1:8000/`. The project models an ISP CRM host and separately installed billing, tickets, and monitoring apps. Each extension app contributes through its own `ui.py`; the host template has no imports of those apps.

## Dashboard cards: host markup, plugin data

`crm_core.contracts.DashboardCard` is the host-owned value contract. Core CRM, billing, and tickets return `DataItem` values through `DataProviderContribution`. A provider can return several values or none. The host uses `slot_data` and owns the HTML, CSS, and safe escaping. Toggle the ticket provider with `/?ticket_metrics=0` and `/?ticket_metrics=1`.

The dashboard also has a template contribution slot for widgets whose complete markup belongs to an extension. This demonstrates why typed data and template contributions coexist.

## Navigation and actions

The sidebar combines flat CRM and billing links with a grouped tickets menu. `slot_menu` returns a list; group entries contain `children`. The current route is marked active. The customer list resolves row actions inside each row with `object=customer`; a past-due review action appears only for Harbor Cafe through an object-aware visibility predicate.

The customer detail includes a GET action and a POST action. The host template renders POST actions as CSRF-protected forms. Visit `/customers/3/` for the past-due billing panel. The endpoint example is intentionally simple; real actions still need authorization in the view.

## Visibility, empty slots, and failures

Ticket metrics demonstrate feature policy and an empty provider result. Customer status drives object-aware context in billing. The customer header badge slot demonstrates an empty slot and its placeholder. For a controlled failure, open `/?demo_failure=1`; the simulated monitoring timeout is isolated while `STRICT=False`. The regular dashboard remains healthy.

## Django 6 template partials

Billing and tickets use named partial contributions on Django 6+. Their app declarations select equivalent standalone templates on Django 5.2, where partial addressing is unavailable. `/dashboard-summary/` demonstrates a full page response and an `HX-Request: true` fragment response. On Django 5.2, the view selects a separate-file fragment fallback; on Django 6+, it renders the named partial. The overlay script is suppressed on HX requests.

## Developer diagnostics

```bash
python example_project/manage.py list_slots
python example_project/manage.py export_slot_catalog --format json
```

With `DEBUG=True`, use `?slots=1` to show the overlay and open `/__djslots__/` for the inspector. `check_slots` validates declared slots, contribution IDs/kinds, templates, URLs, feature configuration, and provider data types.

To see app removal at the real startup boundary, run `python example_project/manage.py list_slots --json --settings=isp_crm.settings_without_optional_apps`. That settings module removes tickets and monitoring from `INSTALLED_APPS`; a fresh process builds a new snapshot without their contributions. In a deployment, make the equivalent `INSTALLED_APPS` change and restart/redeploy the Django processes.
