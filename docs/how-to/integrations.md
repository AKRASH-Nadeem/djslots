# Partials, Cotton, Components, and HTMX

## Django template partials (`#partial_name`)

=== "Django 6.0+"

    Define named fragments in a template with `{% partialdef %}` and reference them with `#partial_name` in either `SlotSpec.template` or `Contribution.template`:

    ```django
    {# billing/templates/billing/partials/slots.html #}
    {% partialdef subscriber_mrr_card %}
      <div class="card">
        <h3>Monthly Recurring</h3>
        <p>{{ value }}</p>
      </div>
    {% endpartialdef %}
    ```

    ```python
    contribute(
        Contribution(
            id="billing.subscriber_mrr_card",
            slot="crm.dashboard.subscriber_cards",
            template="billing/partials/slots.html#subscriber_mrr_card",
        )
    )
    ```

=== "Django 5.2"

    Template partial addressing (`#partial_name`) requires Django `>= 6.0` (enforced by `djslots.E009` and `ValueError` at declaration time). On Django 5.2, place each fragment in its own `.html` file:

    ```python
    contribute(
        Contribution(
            id="billing.subscriber_mrr_card",
            slot="crm.dashboard.subscriber_cards",
            template="billing/partials/subscriber_mrr_card.html",
        )
    )
    ```

## `django-cotton` components

Install `django-cotton` and add `"django_cotton"` to `INSTALLED_APPS`. Invoke Cotton components inside a contribution template:

```django
{# billing/templates/cotton/account_card.html #}
<div class="account-card">{{ title }}</div>
```

```django
{# billing/templates/billing/account_card.html #}
<c-account-card :title="account_name" />
```

```python
contribute(
    Contribution(
        id="billing.account_card",
        slot="crm.customer.detail.sidebar",
        template="billing/account_card.html",
        context_fn=lambda ctx: {"account_name": ctx["object"].name},
    )
)
```

## `django-components`

Render `django-components` tags (`{% component "..." %}`) inside any `Contribution` template; `djslots` passes `slot_ctx` and `context_fn` keys cleanly through Strategy B `context.push()`.

## HTMX partial swaps and CSP nonces

- **HTMX:** When `HX-Request: true` or `request.htmx` is truthy, `djslots` automatically skips injecting `<script src=".../overlay.js">` into partial responses while still emitting `<!--djslots:start ...-->` markers so `overlay.js` re-discovers swapped slots on `htmx:afterSwap`.
- **CSP:** Set `request.csp_nonce` (e.g., via `django-csp`) and `djslots` attaches `nonce="..."` to the injected `overlay.js` `<script>` tag.

## Host-owned vs. contribution-owned HTMX

Choose the ownership model based on who controls the HTML:

| Pattern | `allow_custom_template` | Who writes `hx-*` | Best for |
|---|---|---|---|
| **Contribution-owned** | `True` (`ITEM` / `LIST`) | Plugin template | Lazy-loaded panels (`hx-trigger="revealed"` / `"load"`), polling widgets |
| **Host-owned** | `False` (`AGGREGATE`) | Host template | Action bars, row actions, menus where `SlotSpec.validator` allow-lists `method`, `swap`, `target`, and relative `url` |

### Contribution-owned lazy panel (`tickets.customer_panel`)

Render a lightweight skeleton in the slot and let HTMX fetch the panel from a permission-checked endpoint:

```django
{# tickets/templates/tickets/partials/customer_panel_lazy.html #}
<div id="{{ dom_id }}"
     hx-get="{{ panel_url }}"
     hx-trigger="load, tickets:changed from:body"
     hx-swap="innerHTML">
  <div class="card">Loading open tickets (HTMX)...</div>
</div>
```

Always enforce authorization (`@permission_required(..., raise_exception=True)`) and `@vary_on_headers("HX-Request")` on the fragment view.

### Host-owned HTMX action bar (`crm.customer.detail.hx_actions`)

The host owns the button markup and validates plugin-supplied arguments (`url`, `method`, `target`, `swap`, `vals`) in `SlotSpec.validator`:

```django
{# crm_core/partials/hx_action_bar.html #}
{% load crm_htmx %}
<div class="hx-action-bar">
{% for a in actions %}
  <button type="button" class="btn"
          hx-{{ a.method|default:'get' }}="{{ a.url }}"
          hx-target="{{ a.target|default:'#customer-main' }}"
          hx-swap="{{ a.swap|default:'innerHTML' }}"
          {% if a.vals %}hx-vals="{{ a.vals|hx_json }}"{% endif %}
          {% if a.confirm %}hx-confirm="{{ a.confirm }}"{% endif %}>
    {{ a.label }}
  </button>
{% endfor %}
</div>
```

Set `<body hx-headers='{"X-CSRFToken": "{{ csrf_token }}"}'>` once in your base layout so `hx-post` contributions work with Django CSRF protection.

### Cross-plugin refresh via `HX-Trigger` & `slot_fragment`

```mermaid
sequenceDiagram
    autonumber
    participant User as Browser (htmx + Alpine)
    participant Bill as billing:send_reminder (POST)
    participant Frag as Host slot_fragment
    User->>Bill: hx-post from host-owned action bar
    Bill-->>User: 200 toast + hx-swap-oob + HX-Trigger: customer-sidebar-refresh
    User->>Frag: hx-get /slots/crm.customer.detail.sidebar/fragment/?pk=3
    Frag-->>User: Re-rendered sidebar (overlay.js skipped on HX-Request)
```

![Customer detail showing HTMX toasts, OOB status, Alpine Invoice Breakdown, lazy tickets panel, and ?slots=1 overlay](../assets/demo-htmx-alpine-detail.png)

## Alpine.js & plugin asset slots

- **Host-owned Alpine shells:** Wrap `{% slot %}` in `x-data="{ open: false }"` for dropdowns, tabs, or modals. Never use `x-show` for authorization—use `permissions=` or `visible=`.
- **Contribution-owned Alpine components:** Pass server data via `{{ data|json_script:dom_id }}` with a per-item `dom_id` (never interpolate user strings into `x-data="{ ... }"`).
- **Script ordering with `crm.page.assets`:** Place `{% slot "crm.page.assets" %}` **before** `<script src=".../alpine.min.js" defer></script>` in `<head>` so `alpine:init` listeners register before Alpine boots, and re-initialize swapped subtrees on `htmx:afterSettle` (`Alpine.initTree(evt.detail.target)`).
