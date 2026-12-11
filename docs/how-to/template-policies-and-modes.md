# Template policies and render modes

Every `SlotSpec` requires a non-empty `template` and explicitly declares both **who controls the template** (`allow_custom_template`) and **how items are rendered** (`render_mode`).

## Choosing a template policy

### 1. Host-enforced template (`allow_custom_template=False`)

Use this when the host owns 100% of the HTML and CSS (for example, navigation bars, action toolbars, or standardized KPI grids). Plugins pass data via `context_fn` only; passing `Contribution(template=...)` fails `check_slots` with `djslots.E005`.

```python
declare(
    SlotSpec(
        name="crm.page.header.actions",
        description="Top-right page header action buttons.",
        template="crm_core/partials/action_buttons.html",
        allow_custom_template=False,
        render_mode=RenderMode.AGGREGATE,
        items_key="actions",
    )
)
```

### 2. Hybrid default-with-override (`allow_custom_template=True`)

Use this when the host provides a standard card/widget template, while allowing specialized plugins to supply their own custom `Contribution(template=...)` when needed.

```python
declare(
    SlotSpec(
        name="crm.dashboard.subscriber_cards",
        description="Subscriber overview KPI cards.",
        template="crm_core/partials/kpi_card.html",
        allow_custom_template=True,
        version=2,
    )
)
```

- A contribution that **omits `template`** uses `crm_core/partials/kpi_card.html`.
- A contribution that **sets `template="billing/partials/slots.html#subscriber_mrr_card"`** renders its custom template instead.

### 3. Reusing slot data across template variants (`{% slot ... template="..." %}`)

You can override the slot's default template at a specific `{% slot %}` call site without changing any contributions:

```django
{# Compact inline KPI bar on the Customers list page, reusing the dashboard KPI data #}
<div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:1rem;">
  {% slot "crm.dashboard.subscriber_cards" template="crm_core/partials/kpi_compact.html" %}
</div>
```

Template resolution precedence is deterministic: `Contribution.template` (if allowed) $\rightarrow$ `{% slot ... template="..." %}` $\rightarrow$ `SlotSpec.template`.

![Customers list showing compact KPI variant bar and inline/row actions](../assets/demo-customers-list.png)

## Choosing a `RenderMode`

| Mode | Template loop owner | `context_fn` return | `SlotSpec.validator` input | Best for |
|---|---|---|---|---|
| `RenderMode.ITEM` *(default)* | `djslots` (loops if `list[dict]`) | `dict` or `list[dict]` | Each `dict` individually | Cards, panels, badges, batch KPIs |
| `RenderMode.LIST` | Template (`{% for x in items %}`) | Required `list[dict]` | Whole `list[dict]` | Per-plugin feeds/tables needing list-level validation |
| `RenderMode.AGGREGATE` | Host wrapper (`{% for x in items %}`) | Required `dict` or `list[dict]` | Each `dict` before merge | Menus, dropdowns, action bars, shared `<ul>` lists |

## Configuring data-driven placeholders

Instead of a separate placeholder template file, `SlotSpec.placeholder` accepts **data** shaped to match `render_mode` and renders it through `SlotSpec.template` with `is_placeholder=True` (and `slot_ctx.is_placeholder == True`), bypassing `SlotSpec.validator`:

```python
declare(
    SlotSpec(
        name="crm.customer.header.badges",
        description="Status badges next to the customer name.",
        template="crm_core/partials/badge.html",
        placeholder={"label": "+ Badge Slot"},
        placeholder_in_prod=False,  # shown only when ?slots=1 overlay is active
    )
)
```

```django
{# crm_core/partials/badge.html #}
{% if is_placeholder %}
  <span class="badge-ghost">{{ label|default:"+ Badge Slot" }}</span>
{% else %}
  <span class="badge">{{ label }}</span>
{% endif %}
```

![Customer detail page showing data-driven + Badge Slot placeholder and More dropdown](../assets/demo-customer-detail.png)
