# Comparison: `djslots`, Django 6.0 Partials & Alternatives

`djslots` solves a specific architectural problem: **decoupling host templates from independent apps in `INSTALLED_APPS`**. Below is how it compares to Django 6.0's built-in Template Partials and other common Django patterns.

---

## `djslots` vs. Django 6.0 Template Partials (`{% partialdef %}` / `{% partial %}`)

A frequent question on Django 6.0+ is: *"Django 6.0 ships Template Partials out of the box—when do I need `djslots`?"*

They solve **different problems** and **work together**:

| Dimension | Django 6.0 Template Partials | `djslots` |
| :--- | :--- | :--- |
| **Primary goal** | Define & reuse named fragments inside a template file (great for DRY templates and HTMX fragment responses). | Let independent apps in `INSTALLED_APPS` inject UI into shared host templates **with zero edits to the host**. |
| **Who knows about whom?** | **Explicit coupling:** The host template calls `{% partial "name" %}` (or a view renders `template.html#name`). | **Inversion of control:** The host declares `{% slot "crm.customer.detail.sidebar" %}` with **zero knowledge** of which plugin apps exist. |
| **Adding / removing an app** | Requires editing the host template or view. | Add or remove the app in `INSTALLED_APPS` and restart—host templates never change. |
| **Validation & tooling** | Template syntax only. | Startup validation (`manage.py check_slots`), deterministic `weight` ordering, `permissions=` / `feature=` presentation gates, per-render failure handling, structured menu/action helpers, and `?slots=1` debug overlay. |

### When to Use What

- **Use Django 6.0 Template Partials alone** when one app owns both the host template and the fragment (e.g., returning an HTMX table row or reusing a card inside the same app).
- **Use `djslots` alone** when independent apps need to contribute full templates, `CallableContribution` functions, `MenuItem` links, or `Action` buttons into a shared host layout.
- **Use both together** when a plugin app groups multiple small UI fragments into one file using `{% partialdef %}` and contributes each fragment to different host slots via `TemplateContribution(template="app/file.html#partial_name")`.

### Real Example: Django 6.0 Partials Inside `djslots` (`example_project`)

In `example_project`, `billing` defines two Django 6.0 partials in `billing/templates/billing/partials/slots.html`:

```django
{% partialdef subscriber_mrr_card %}
<div class="card">
  <h3>Monthly Recurring</h3>
  <p>$4,250</p>
</div>
{% endpartialdef %}

{% partialdef row_pay_btn %}
<a href="{% url 'billing:invoices' %}">$ Pay</a>
{% endpartialdef %}
```

And `billing/ui.py` contributes them into two separate `crm_core` slots using `#partial` addressing:

```python
from djslots import TemplateContribution, contribute

contribute(
    TemplateContribution(
        id="billing.subscriber_mrr_card",
        slot="crm.dashboard.subscriber_cards",
        template="billing/partials/slots.html#subscriber_mrr_card",
        weight=25,
    )
)
contribute(
    TemplateContribution(
        id="billing.row_pay_btn",
        slot="crm.customer.list.inline_actions",
        template="billing/partials/slots.html#row_pay_btn",
        weight=10,
    )
)
```

![Django 6.0 #partial contributions rendered inside djslots slots and inspected in /__djslots__/](assets/demo-partials-in-slots.gif)

---

## Comparison with Other Django Patterns

| Approach | Host template edits to add an app? | Startup validation (`check_slots`)? | Permission / feature gating? | CSS / markup lock-in? | Best for |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **`djslots`** | **No** | **Yes** | **Built-in** | **None** | Multi-app platforms, modular monoliths, SaaS cores |
| **Django 6.0 Partials** | Yes | No | Manual `{% if %}` | None | Fragment reuse & HTMX responses within known templates |
| **`{% include %}` / inheritance** | Yes | No | Manual `{% if %}` | None | Single monolithic apps with fixed features |
| **Template overrides** | No (fragile) | No | Manual | None | Replacing a single third-party template wholesale |
| **`django-components` / `django-cotton`** | Yes | N/A (widgets) | Manual | Component-scoped | Reusable UI design systems & widgets |
| **Custom template tags / signals** | No (ad-hoc) | No | Roll-your-own | Roll-your-own | One-off hooks without a shared contract |

> **Note:** `djslots` can render templates that use `django-components`, `django-cotton`, or Django 6.0 `#partial` fragments inside a `TemplateContribution`, so they are complementary rather than mutually exclusive.
