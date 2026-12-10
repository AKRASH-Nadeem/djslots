# djslots

[![CI](https://github.com/AKRASH-Nadeem/djslots/actions/workflows/ci.yml/badge.svg)](https://github.com/AKRASH-Nadeem/djslots/actions/workflows/ci.yml)
[![PyPI version](https://img.shields.io/pypi/v/djslots)](https://pypi.org/project/djslots/)
[![Python versions](https://img.shields.io/pypi/pyversions/djslots)](https://pypi.org/project/djslots/)
[![Django versions](https://img.shields.io/badge/django-5.2%20%7C%206.0%20%7C%206.1-0c4b33)](https://www.djangoproject.com/)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue)](LICENSE)

**Static UI extension points for modular Django applications.**

> Stop editing host templates every time a new app needs a button or panel on the page. Declare a slot once. Let any installed trusted app fill it. Remove the app and restart to rebuild the UI registry. The package itself adds **zero database tables**.

[PyPI](https://pypi.org/project/djslots/) · [Documentation](https://akrash-nadeem.github.io/djslots/) · [Trial Report](https://github.com/AKRASH-Nadeem/djslots/issues/new?template=trial-report.yml) · [Roadmap & RFCs](https://github.com/AKRASH-Nadeem/djslots/discussions)

> [!IMPORTANT]
> **Help me test `djslots` before `1.0`:** Looking for developers with existing multi-app Django projects to spend 15 minutes trying `djslots` on a throwaway branch and share what worked, broke, or felt awkward. [Submit a 2-minute Trial Report](https://github.com/AKRASH-Nadeem/djslots/issues/new?template=trial-report.yml) or join [GitHub Discussions](https://github.com/AKRASH-Nadeem/djslots/discussions)—your feedback directly shapes `v1.0`.

---

## Why `djslots`?

Modular Django applications often hit a wall when multiple independent apps need to inject panels, action buttons, or navigation items into shared host templates. Without a contract, teams resort to editing host templates for every new feature, scattering brittle template overrides across apps, or coupling core views to optional plugins.

`djslots` provides a **startup-discovered** extension layer: the host app declares named *slots* in `slots.py` and places `{% slot %}`, `{% slot_items %}`, `{% slot_menu %}`, or `{% slot_data %}` tags in its templates. Once that contract exists, installed trusted apps can contribute UI blocks, typed card/tab data, or structured menu/action data from `ui.py` without further host-template edits. The package adds no database tables and imposes no CSS or component lock-in.

### Before & After

```django
{# BEFORE: host template coupled to every optional app #}
{% if "billing" in INSTALLED_APPS %}
  {% include "billing/balance_panel.html" %}
{% endif %}
{% if "support" in INSTALLED_APPS %}
  {% include "support/tickets_panel.html" %}
{% endif %}
```

```django
{# AFTER: host template never changes when apps are added or removed #}
{% load djslots %}
{% slot "crm.customer.detail.sidebar" object=customer %}
```

```python
# billing/ui.py — independent app contributes with zero edits to the host
from djslots import TemplateContribution, contribute

contribute(
    TemplateContribution(
        id="billing.customer_balance",
        slot="crm.customer.detail.sidebar",
        template="billing/balance_panel.html",
    )
)
```

![djslots ISP CRM Demo walkthrough with ?slots=1 overlay and inspector](docs/assets/demo-overlay.gif)

### Who It Is For
- Modular Django platforms, SaaS cores, and internal portals where separately maintained trusted apps extend shared screens.
- Teams that want strict startup validation (`manage.py check_slots`), predictable permissions/feature gating, and full ownership of HTML/CSS.

### Who It Is Not For (and Alternatives)
- **Single monolithic apps** with no independent plugins: plain `{% include %}` or template inheritance is simpler.
- **Runtime user-configurable dashboards** stored in a database: `djslots` is intentionally static-per-boot (`INSTALLED_APPS`).
- **Pre-styled UI kits / admin replacements:** `djslots` ships zero CSS. Compare with Django 6.0 Template Partials (`{% partial %}`), Django template overrides, `django-admin` customization, or component libraries like `django-components` / `cotton` when you want reusable UI widgets rather than cross-app extension points (see [Comparison & Django 6.0 Partials](https://akrash-nadeem.github.io/djslots/comparison/)).

---

## Installation

```bash
pip install djslots
```

Or with `uv`:

```bash
uv add djslots
```

- **Supported Python:** `3.12`, `3.13`, `3.14`
- **Supported Django:** `5.2`, `6.0`, `6.1`

> [!NOTE]
> **0.1.0 Alpha Caveat:** `djslots` is currently in `0.1.0` alpha. Slot names and public APIs may change before `1.0`. Applications and installed apps control the visibility of contributions.

---

## Architecture

```text
Host App (slots.py) ──▶ declare(SlotSpec) ──┐
                                            ├──▶ Startup Snapshot (Frozen) ──▶ slot / slot_items / slot_menu / slot_data
Plugin App (ui.py)  ──▶ contribute(...)  ───┘      (AppConfig.ready)            (Visibility + Failure Isolation)
```

1. **Startup:** `AppConfig.ready()` autodiscovers `slots.py` and `ui.py` across `INSTALLED_APPS` and freezes everything into a thread-safe `Snapshot`.
2. **Rendering:** `TemplateContribution` uses Strategy B (`get_template(...).template.render(context)` inside `context.push(extra)`), so context processors run **once per page** and variables never leak.

Use `DataProviderContribution` when one app needs to supply a variable number of typed values (for example, cards with different labels, icons, and semantic tones) while the host keeps control of the shared HTML. See [UI extension scenarios](docs/scenarios.md), the [contribution reference](docs/contributions.md), and the runnable [example project tour](docs/example-project.md).

---

## Quickstart & Real Extension Example

1. Add `"djslots"` to `INSTALLED_APPS` (ensure `django.template.context_processors.request` is enabled).
2. **Host app** declares a slot in `crm_core/slots.py` and renders it in a template:

```python
# crm_core/slots.py
from djslots import SlotSpec, declare

declare(SlotSpec(name="crm.customer.detail.sidebar", description="Customer sidebar panels"))
```

```django
{% load djslots %}
{% slot "crm.customer.detail.sidebar" object=customer %}
```

3. **Plugin app** contributes to that slot from `billing/ui.py` with zero edits to `crm_core`:

```python
# billing/ui.py
from djslots import TemplateContribution, contribute

contribute(
    TemplateContribution(
        id="billing.customer_balance",
        slot="crm.customer.detail.sidebar",
        template="billing/balance_panel.html",
        permissions=("billing.view_invoice",),
        feature="billing_addon",
        weight=100,
    )
)
```

---

## Before Adopting It & Security Warning

- **Trust model (important):** `djslots` plugins are **not sandboxed**. `CallableContribution.render`, `context_fn`, `visible` predicates, callable `SlotSpec.placeholder`, and `PERMISSION_CHECKER` / `FEATURE_CHECKER` hooks execute arbitrary Python in your Django process. Only install trusted apps in `INSTALLED_APPS`.
- **Hiding is not authorizing:** `permissions=`, `feature=`, `models=`, and `visible=` control UI presentation only—always protect underlying views with Django permissions.
- **Static per boot:** Adding or removing contributions requires changing `INSTALLED_APPS` and restarting the process.
- See [SECURITY.md](SECURITY.md) for built-in protections (`SafeString` enforcement, `Action.href` scheme validation, CSP-safe DEBUG overlay).

---

## Try It in Your Existing Project in 15 Minutes

`djslots` creates **zero database tables and zero migrations**—if it isn't a fit, you just delete one branch.

1. Create a throwaway branch (`git checkout -b test-djslots`), install `djslots`, add `"djslots"` to `INSTALLED_APPS`, and confirm `django.template.context_processors.request` is enabled.
2. Pick one shared template in your project that multiple apps extend (e.g., a detail sidebar, action toolbar, or navbar).
3. Declare one `SlotSpec` in `<host_app>/slots.py` and place `{% load djslots %}{% slot "..." %}` in that template.
4. Move one secondary app's UI block into `<plugin_app>/ui.py` using `TemplateContribution`.
5. Run `python manage.py check_slots` and `python manage.py list_slots`.
6. Remove the secondary app from `INSTALLED_APPS`, restart, and confirm the host page still renders cleanly.
7. Tell us how it went in a [Trial Report](https://github.com/AKRASH-Nadeem/djslots/issues/new?template=trial-report.yml) (even *"not a fit because..."* helps!).

See [Migrating an Existing App](docs/migrating-existing-app.md) for a step-by-step Before/After walkthrough.

---

## Try the Live Demo (`example_project`)

The repository includes an ISP CRM demo showing real host declarations in [example_project/crm_core/slots.py](example_project/crm_core/slots.py) and independent plugin contributions in [example_project/billing/ui.py](example_project/billing/ui.py):

```bash
uv sync --extra dev
uv run python example_project/manage.py migrate
uv run python example_project/manage.py runserver
```

Useful demo commands and inspection tools:

```bash
uv run python example_project/manage.py check_slots
uv run python example_project/manage.py list_slots
```

Append `?slots=1` to any page when `DEBUG=True` to toggle the interactive slot overlay (`?slots=0` disables it):

![ISP CRM Demo with djslots DEBUG overlay](docs/assets/demo-overlay.png)

---

## Configuration (`DJSLOTS` in `settings.py`)

```python
DJSLOTS = {
    "DEBUG_OVERLAY": DEBUG,
    "STRICT": False,
    "PERMISSION_CHECKER": "myapp.slots_hooks.has_permission",
    "FEATURE_CHECKER": "myapp.slots_hooks.is_feature_enabled",
}
```

## Development

```bash
uv venv --python 3.13
uv pip install -e ".[dev]"
.venv/bin/pytest --cov=djslots --cov-fail-under=90
.venv/bin/ruff check src tests example_project benchmarks
.venv/bin/mypy src
```

## Contributing, Roadmap & Feedback

- **Documentation:** [Full Docs](https://akrash-nadeem.github.io/djslots/)
- **Feedback & Roadmap:** Join [GitHub Discussions](https://github.com/AKRASH-Nadeem/djslots/discussions) to ask questions, share ideas, or comment on `v1.0` API RFCs.
- **Contributing:** See [CONTRIBUTING.md](CONTRIBUTING.md) and [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).
- **Security:** See [SECURITY.md](SECURITY.md).
