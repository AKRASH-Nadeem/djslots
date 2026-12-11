# Migrating an existing app

You do not need to rewrite your project to adopt `djslots`. Because `djslots` creates **zero database tables and zero migrations**, you can migrate one shared template at a time.

## Pattern 1: Shared detail sidebar (`{% include %}` chains → `SlotSpec`)

### Before

```django
{# crm_core/templates/crm_core/customer_detail.html #}
<aside class="sidebar">
  {% if "billing" in INSTALLED_APPS %}
    {% include "billing/balance_panel.html" %}
  {% endif %}
  {% if "support" in INSTALLED_APPS %}
    {% include "support/tickets_panel.html" %}
  {% endif %}
</aside>
```

### After

1. **Declare the slot in `crm_core/slots.py`:**

```python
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

2. **Replace the `{% include %}` chain in `customer_detail.html`:**

```django
{% load djslots %}
<aside class="sidebar">
  {% slot "crm.customer.detail.sidebar" object=customer %}
</aside>
```

3. **Contribute from `billing/ui.py`:**

```python
from djslots import Contribution, contribute

contribute(
    Contribution(
        id="billing.customer_balance",
        slot="crm.customer.detail.sidebar",
        template="billing/balance_panel.html",
        weight=100,
    )
)
```

## Pattern 2: Shared navigation bar (`RenderMode.AGGREGATE`)

### Before

```django
{# core/templates/base.html #}
<nav>
  <a href="{% url 'dashboard' %}">Dashboard</a>
  {% if perms.billing.view_invoice %}
    <a href="{% url 'billing:invoices' %}">Invoices</a>
  {% endif %}
</nav>
```

### After

1. **Declare an `AGGREGATE` slot with a host wrapper template:**

```python
# core/slots.py
from djslots import RenderMode, SlotSpec, declare

declare(
    SlotSpec(
        name="core.nav.main",
        description="Primary navigation items.",
        template="core/partials/nav_menu.html",
        allow_custom_template=False,
        render_mode=RenderMode.AGGREGATE,
        items_key="items",
    )
)
```

```django
{# core/templates/core/partials/nav_menu.html #}
<ul>
  {% for item in items %}
    <li><a href="{{ item.url }}" class="{% if item.active %}active{% endif %}">{{ item.label }}</a></li>
  {% endfor %}
</ul>
```

2. **Contribute menu data from `billing/ui.py`:**

```python
from django.urls import reverse
from djslots import Contribution, contribute

contribute(
    Contribution(
        id="billing.nav_invoices",
        slot="core.nav.main",
        context_fn=lambda ctx: {
            "label": "Invoices",
            "url": reverse("billing:invoices"),
            "active": ctx.request.path == reverse("billing:invoices"),
        },
        permissions=("billing.view_invoice",),
        weight=200,
    )
)
```

3. **Render the slot in `base.html`:**

```django
{% load djslots %}
<nav>
  {% slot "core.nav.main" %}
</nav>
```

Run `python manage.py check_slots` to verify all slots and contributions.
