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
