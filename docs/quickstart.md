# Quickstart

## 1. Enable `djslots`

Add `"djslots"` to `INSTALLED_APPS` and ensure `django.template.context_processors.request` is enabled in `TEMPLATES`:

```python
INSTALLED_APPS = [
    ...,
    "djslots",
    "crm_core",
    "billing",
]
```

## 2. Declare a Slot (Host App)

Create `crm_core/slots.py`:

```python
from djslots import SlotSpec, declare

declare(
    SlotSpec(
        name="crm.customer.detail.sidebar",
        description="Customer sidebar panels",
        placeholder="crm/slots/panel_placeholder.html",
        meta={"accepts": "panel"},
    )
)
```

Render the slot in a host template:

```django
{% load djslots %}
{% slot "crm.customer.detail.sidebar" object=customer %}
```

## 3. Contribute from a Plugin App

Create `billing/ui.py`:

```python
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

## 4. Verify Slots

```bash
python manage.py check_slots
python manage.py list_slots
```
