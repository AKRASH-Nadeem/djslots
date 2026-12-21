# djslots

[![CI](https://github.com/AKRASH-Nadeem/djslots/actions/workflows/ci.yml/badge.svg)](https://github.com/AKRASH-Nadeem/djslots/actions/workflows/ci.yml)
[![PyPI version](https://img.shields.io/pypi/v/djslots)](https://pypi.org/project/djslots/)
[![Python versions](https://img.shields.io/pypi/pyversions/djslots)](https://pypi.org/project/djslots/)
[![Django versions](https://img.shields.io/badge/django-5.2%20%7C%206.0%20%7C%206.1-0c4b33)](https://www.djangoproject.com/)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue)](https://github.com/AKRASH-Nadeem/djslots/blob/main/LICENSE)

**WordPress-like UI extensibility slots for Django applications.**

> Stop editing host templates every time an app needs a button, menu item, or panel on the page. Declare a slot once, let any installed app contribute, and let `djslots` handle visibility, validation, contract versioning, and failure isolation—with **zero database tables**.

[Documentation](https://akrash-nadeem.github.io/djslots/) · [PyPI](https://pypi.org/project/djslots/) · [Trial Report](https://github.com/AKRASH-Nadeem/djslots/issues/new?template=trial-report.yml) · [Roadmap & Discussions](https://github.com/AKRASH-Nadeem/djslots/discussions)

---

## Before & After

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
{# AFTER: host template stays clean as apps are added or removed #}
{% load djslots %}
{% slot "crm.customer.detail.sidebar" object=customer %}
```

```python
# crm_core/slots.py — host declares the slot contract
from djslots import SlotSpec, declare

declare(
    SlotSpec(
        name="crm.customer.detail.sidebar",
        description="Panels displayed in the customer detail sidebar.",
        template="crm_core/partials/default_widget.html",
        allow_custom_template=True,
    )
)
```

```python
# billing/ui.py — independent app contributes with zero edits to crm_core
from djslots import Contribution, contribute

contribute(
    Contribution(
        id="billing.customer_balance",
        slot="crm.customer.detail.sidebar",
        template="billing/balance_panel.html",
        permissions=("billing.view_invoice",),
    )
)
```

![ISP CRM Demo walkthrough with djslots DEBUG overlay and inspector](https://raw.githubusercontent.com/AKRASH-Nadeem/djslots/main/docs/assets/demo-overlay.gif)

---

## Key Capabilities

- **Unified `Contribution` & host-controlled templates:** Slots enforce a single host template (`allow_custom_template=False`), allow custom overrides (`allow_custom_template=True`), or switch variants per call site (`{% slot "name" template="..." %}`).
- **Three explicit render modes:** `ITEM` (single `dict` or contribution-side batch `list[dict]`), `LIST` (per-contribution template loop), and `AGGREGATE` (whole-slot merged menu/toolbar loop).
- **Context validation & concurrent multi-version slots:** Host-defined `SlotSpec.validator` functions, multiple concurrent `SlotSpec` versions per slot (`{% slot "name" version=1 %}` alongside `version=2`), and operator-based `Contribution.version` ranges (`">=1, <4, !=2"`) with `ctx.slot_version`.
- **Lifecycle governance & startup checks:** `EXPERIMENTAL` opt-in (`W030`), `DEPRECATED` migration hints (`W020`), alias collision detection (`E008`), and `manage.py check_slots` CI validation.
- **DEBUG visual overlay & inspector:** Toggle `?slots=1` / `?slots=0` for color-coded slot outlines (stable, experimental, deprecated) and hover popovers, or open `/__djslots__/`.

---

## Installation

```bash
pip install djslots
```

Or with `uv`:

```bash
uv add djslots
```

- **Python:** `3.12`, `3.13`, `3.14`
- **Django:** `5.2`, `6.0`, `6.1`

---

## Documentation

The full documentation at [akrash-nadeem.github.io/djslots](https://akrash-nadeem.github.io/djslots/) is organized using the **Diátaxis** framework:

| Quadrant | Start Here | Purpose |
|---|---|---|
| **Tutorials** | [Your first slot and plugin](https://akrash-nadeem.github.io/djslots/tutorials/first-slot-and-plugin/) | Step-by-step hands-on introduction |
| **How-To Guides** | [Template policies & render modes](https://akrash-nadeem.github.io/djslots/how-to/template-policies-and-modes/) · [Batching & validation](https://akrash-nadeem.github.io/djslots/how-to/batching-and-validation/) · [Versioning & lifecycle](https://akrash-nadeem.github.io/djslots/how-to/versioning-and-lifecycle/) | Practical recipes for every pattern |
| **Reference** | [Slot API](https://akrash-nadeem.github.io/djslots/reference/slot-api/) · [Contributions API](https://akrash-nadeem.github.io/djslots/reference/contributions-api/) · [System checks](https://akrash-nadeem.github.io/djslots/reference/system-checks/) | Complete API, operator, and CLI lookup |
| **Explanation** | [Architecture & rendering](https://akrash-nadeem.github.io/djslots/explanation/architecture-and-rendering/) · [Comparison](https://akrash-nadeem.github.io/djslots/explanation/comparison/) · [FAQ](https://akrash-nadeem.github.io/djslots/explanation/faq/) | Design rationale, security, and trade-offs |

---

## Try the Live Demo (`example_project`)

With Docker, no local Python or `uv` install is needed. From the repository root, run:

```bash
docker compose up
```

This builds the demo image, migrates the database, checks slot declarations, and serves the ISP CRM at <http://127.0.0.1:8000>.

Alternatively, run it locally with `uv`:

```bash
uv sync --extra dev
pip install -r example_project/requirements.txt
python example_project/manage.py migrate
python example_project/manage.py check_slots
python example_project/manage.py runserver
```

Append `?slots=1` to any page when `DEBUG=True` to enable the interactive overlay, or visit `/__djslots__/`.

## Security

`djslots` plugins execute Python inside your Django process and are **not sandboxed**—only install trusted apps in `INSTALLED_APPS`. See [SECURITY.md](https://github.com/AKRASH-Nadeem/djslots/blob/main/SECURITY.md) for details.
