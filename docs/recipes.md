# Recipes

Short, copy-pasteable patterns for common multi-app UI extension points.

## 1. Django 6.0 `#partial` Addressing (`TemplateContribution`)

Define multiple small fragments in a single template using Django 6.0 `{% partialdef %}` and contribute each one to a different slot:

```django
{# billing/templates/billing/partials/slots.html #}
{% partialdef subscriber_mrr_card %}
<div class="card">
  <h3>Monthly Recurring</h3>
  <p>$4,250</p>
</div>
{% endpartialdef %}
```

```python
# billing/ui.py
from djslots import TemplateContribution, contribute

contribute(
    TemplateContribution(
        id="billing.subscriber_mrr_card",
        slot="crm.dashboard.subscriber_cards",
        template="billing/partials/slots.html#subscriber_mrr_card",
        weight=25,
    )
)
```

## 2. Permission & Feature-Gated Panel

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

## 3. Action Toolbar Buttons (`Action` + `{% slot_items %}`)

```python
from djslots import Action, contribute

contribute(
    Action(
        id="billing.new_invoice",
        slot="crm.customer.detail.actions",
        label="New Invoice",
        url_name="billing:invoice_create",
        permissions=("billing.add_invoice",),
        weight=50,
    )
)
```

```django
{% load djslots %}
{% slot_items "crm.customer.detail.actions" object=customer as actions %}
<div class="btn-group">
  {% for action in actions %}
    {% if action.method == "post" %}
      <form method="post" action="{{ action.url }}">{% csrf_token %}<button>{{ action.label }}</button></form>
    {% else %}
      <a class="btn" href="{{ action.url }}">{{ action.label }}</a>
    {% endif %}
  {% endfor %}
</div>
```

## 4. Grouped Sidebar Menu (`MenuGroup` + `MenuItem` + `{% slot_menu %}`)

```python
from djslots import MenuGroup, MenuItem, contribute

contribute(MenuGroup(id="billing.group", slot="core.nav.main", slug="billing", label="Billing", weight=200))
contribute(
    MenuItem(
        id="billing.invoices",
        slot="core.nav.main",
        group="billing",
        label="Invoices",
        url_name="billing:invoices",
        weight=10,
    )
)
```

```django
{% load djslots %}
{% slot_menu "core.nav.main" as menu %}
{% for entry in menu %}
  {% if entry.children %}
    <h4>{{ entry.label }}</h4>
    <ul>
      {% for item in entry.children %}
        <li><a href="{{ item.url }}"{% if item.active %} aria-current="page"{% endif %}>{{ item.label }}</a></li>
      {% endfor %}
    </ul>
  {% else %}
    <a href="{{ entry.url }}"{% if entry.active %} aria-current="page"{% endif %}>{{ entry.label }}</a>
  {% endif %}
{% endfor %}
```

## 5. Variable-Length Typed Cards (`DataProviderContribution`)

The host owns the shared type and presentation. Each plugin may return zero or more typed items with unique keys. The provider must use data already prepared in the request context; it should not query once per card.

```python
# host/contracts.py
from dataclasses import dataclass

@dataclass(frozen=True, slots=True)
class DashboardCard:
    title: str
    value: str
    tone: str
```

```python
# plugin/ui.py
from djslots import DataItem, DataProviderContribution, SlotContext, contribute
from host.contracts import DashboardCard

def cards(ctx: SlotContext) -> list[DataItem]:
    return [
        DataItem(key="overdue", value=DashboardCard("Overdue", "3", "red")),
        DataItem(key="due-soon", value=DashboardCard("Due soon", "8", "amber")),
    ]

contribute(DataProviderContribution(
    id="billing.dashboard_cards",
    slot="host.dashboard.cards",
    provide=cards,
))
```

Declare the contract with `kinds={DataProviderContribution}` and `data_type=DashboardCard`. Then render it with `{% slot_data "host.dashboard.cards" as cards %}` and loop over `entry.value` in host markup. The runnable CRM example shows multiple apps contributing cards, including a provider that returns an empty list when its feature is disabled.

## 6. Dynamic Context via `context_fn`

```python
from djslots import SlotContext, TemplateContribution, contribute

def balance_context(ctx: SlotContext) -> dict[str, object]:
    customer = ctx.get("object")
    return {"balance": getattr(customer, "balance", 0)}

contribute(
    TemplateContribution(
        id="billing.customer_balance",
        slot="crm.customer.detail.sidebar",
        template="billing/balance_panel.html",
        context_fn=balance_context,
    )
)
```

## 7. Callable Contribution (`SafeString`)

```python
from django.utils.html import format_html
from djslots import CallableContribution, SlotContext, contribute

def render_badge(ctx: SlotContext):
    return format_html('<span class="badge">Active</span>')

contribute(
    CallableContribution(
        id="crm.status_badge",
        slot="crm.customer.detail.header",
        render=render_badge,
    )
)
```
