# Migrating an Existing Multi-App Template

You do not need to rewrite your project to evaluate `djslots`. Because `djslots` creates **zero database tables and zero migrations**, you can test it on a single shared template in a throwaway git branch (`git checkout -b test-djslots`) and revert cleanly if it isn't a fit.

## Pattern 1: Shared Detail Sidebar (`{% include %}` chains → `SlotSpec`)

### Before (Host Template Coupled to Optional Apps)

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

Every time a new app needs a sidebar panel, you have to edit `customer_detail.html`.

### After (Protocol-Only Slot + Contributions)

1. **Declare the slot once in `crm_core/slots.py`:**

```python
from djslots import SlotSpec, TemplateContribution, declare

declare(
    SlotSpec(
        name="crm.customer.detail.sidebar",
        description="Panels displayed in the customer detail sidebar.",
        kinds=frozenset({TemplateContribution}),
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

3. **Contribute from `billing/ui.py` (and `support/ui.py`) with zero edits to `crm_core`:**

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

4. **Verify at startup and in the browser:**

```bash
python manage.py check_slots
python manage.py list_slots
```

Remove `"billing"` from `INSTALLED_APPS`, restart the server, and confirm `customer_detail.html` still renders cleanly without `billing`.

---

## Pattern 2: Shared Navigation Bar (`base.html` → `MenuItem` + `{% slot_items %}`)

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

```python
# core/slots.py
from djslots import MenuGroup, MenuItem, SlotSpec, declare

declare(
    SlotSpec(
        name="core.nav.main",
        description="Primary navigation items.",
        kinds=frozenset({MenuGroup, MenuItem}),
    )
)
```

```python
# billing/ui.py
from djslots import MenuItem, contribute

contribute(
    MenuItem(
        id="billing.nav_invoices",
        slot="core.nav.main",
        label="Invoices",
        url_name="billing:invoices",
        permissions=("billing.view_invoice",),
        weight=200,
    )
)
```

```django
{# core/templates/base.html #}
{% load djslots %}
<nav>
  {% slot_items "core.nav.main" as nav_items %}
  {% for item in nav_items %}
    <a href="{{ item.href }}">{{ item.label }}</a>
  {% endfor %}
</nav>
```

> [!TIP]
> Tried this in your own project? Share what worked or where you got stuck in a [Trial Report](https://github.com/AKRASH-Nadeem/djslots/issues/new?template=trial-report.yml).
