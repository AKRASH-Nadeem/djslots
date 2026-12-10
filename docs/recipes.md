# Recipes

Short, copy-pasteable patterns for common multi-app UI extension points.

## 1. Permission & Feature-Gated Panel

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

## 2. Action Toolbar Buttons (`Action` + `{% slot_items %}`)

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
    <a class="btn" href="{{ action.href }}">{{ action.label }}</a>
  {% endfor %}
</div>
```

## 3. Grouped Sidebar Menu (`MenuGroup` + `MenuItem` + `{% slot_menu %}`)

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
{% for group in menu.groups %}
  <h4>{{ group.label }}</h4>
  <ul>
    {% for item in group.items %}
      <li><a href="{{ item.href }}">{{ item.label }}</a></li>
    {% endfor %}
  </ul>
{% endfor %}
```

## 4. Dynamic Context via `context_fn`

```python
from djslots import SlotContext, TemplateContribution, contribute

def balance_context(ctx: SlotContext) -> dict[str, object]:
    customer = ctx.extra.get("object")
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

## 5. Callable Contribution (`SafeString`)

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

## 6. Use a Django 6.0 Template Partial as a Contribution

Define a named fragment in `billing/templates/billing/account.html`.

```django
{% partialdef account_summary %}
  <p>Account {{ account_name }}</p>
{% endpartialdef %}
```

If the host declares the `crm.customer.detail.sidebar` slot, register the
fragment from `billing/ui.py`. The partial renders with the slot's template
context, including `account_name` when the host supplies it.

```python
from djslots import TemplateContribution, contribute

contribute(
    TemplateContribution(
        id="billing.account_summary",
        slot="crm.customer.detail.sidebar",
        template="billing/account.html#account_summary",
    )
)
```

This recipe requires Django 6.0 or later. With Django 5.2, put the same
fragment in its own template file and use that filename as `template`.
