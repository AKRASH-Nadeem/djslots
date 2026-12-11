# Your first slot and plugin

In this tutorial, you declare one UI slot in a host app (`crm_core`), contribute a panel from an independent app (`billing`), and verify the result in Django.

## 1. Install and enable `djslots`

Install `djslots` and add it to `INSTALLED_APPS` in `settings.py`. Confirm that `django.template.context_processors.request` is enabled in your `DjangoTemplates` backend:

```python
# settings.py
INSTALLED_APPS = [
    ...,
    "djslots",
    "crm_core",
    "billing",
]

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                ...,
            ],
        },
    }
]
```

## 2. Declare a slot in the host app

Create `crm_core/slots.py` and declare a slot with a default fallback template:

```python
# crm_core/slots.py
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

Create the fallback template `crm_core/templates/crm_core/partials/default_widget.html`:

```django
<div class="card">
  {% if title %}<h3>{{ title }}</h3>{% endif %}
  {% if body %}<p>{{ body }}</p>{% endif %}
</div>
```

Place the `{% slot %}` tag in your host template:

```django
{# crm_core/templates/crm_core/customer_detail.html #}
{% load djslots %}

<aside class="sidebar">
  {% slot "crm.customer.detail.sidebar" object=customer %}
</aside>
```

## 3. Contribute from a plugin app

Create `billing/ui.py` and register a `Contribution` without editing `crm_core`:

```python
# billing/ui.py
from djslots import Contribution, SlotContext, contribute

def balance_context(ctx: SlotContext) -> dict[str, object]:
    customer = ctx["object"]
    return {"balance": "$149.00" if customer.status == "Past Due" else "$0.00"}

contribute(
    Contribution(
        id="billing.customer_balance",
        slot="crm.customer.detail.sidebar",
        template="billing/balance_panel.html",
        context_fn=balance_context,
        permissions=("billing.view_invoice",),
        weight=100,
    )
)
```

Create `billing/templates/billing/balance_panel.html`:

```django
<div class="card">
  <h3>Billing Balance</h3>
  <p>{{ balance }}</p>
</div>
```

## 4. Verify at startup and in the browser

Run `check_slots` and `list_slots` to validate your declarations and contributions:

```bash
python manage.py check_slots
python manage.py list_slots
```

Start the server and visit the customer detail page. Append `?slots=1` when `DEBUG=True` to inspect slot boundaries visually:

![Clean ISP CRM dashboard rendered with djslots](../assets/demo-dashboard.png)

## Next steps

- Learn how to control templates and choose between `ITEM`, `LIST`, and `AGGREGATE` modes in [Template policies and render modes](../how-to/template-policies-and-modes.md).
- Add data validation and batch contributions in [Batching and context validation](../how-to/batching-and-validation.md).
