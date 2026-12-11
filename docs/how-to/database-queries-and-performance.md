# Database queries and performance

`context_fn(ctx: SlotContext)` runs synchronously during the request lifecycle and supports read-only Django ORM queries (`SELECT`, `.count()`, `.aggregate()`, `list(...)`).

## Running eager read-only queries in `context_fn`

Evaluate QuerySets eagerly inside `context_fn` rather than returning an unevaluated `QuerySet` to the template:

```python
from django.db.models import Sum
from billing.models import Invoice
from djslots import Contribution, SlotContext, contribute

def _customer_balance_ctx(ctx: SlotContext) -> dict[str, object]:
    customer = ctx["object"]  # (1)!
    unpaid_cents = (
        Invoice.objects.filter(customer=customer, is_paid=False)
        .aggregate(total=Sum("amount_cents"))["total"]  # (2)!
        or 0
    )
    return {
        "balance": f"${unpaid_cents / 100:,.2f}",
        "past_due": unpaid_cents > 0,
    }

contribute(
    Contribution(
        id="billing.customer_balance",
        slot="crm.customer.detail.sidebar",
        template="billing/balance_panel.html",
        permissions=("billing.view_invoice",),
        models=("crm_core.customer",),  # (3)!
        context_fn=_customer_balance_ctx,
    )
)
```
{ .annotate }

1. Reads the host-supplied `object` from `SlotContext.kwargs` with zero extra lookups.
2. Evaluates a single `SELECT SUM(...)` eagerly inside `context_fn`, so `DatabaseError` is caught by `djslots`'s failure boundary and counted by `_QueryCounter`.
3. `models=("crm_core.customer",)` short-circuits before `context_fn` if another model (such as `EquipmentNote`) is passed to the slot.

## Avoiding N+1 queries inside table and list loops

When a slot is rendered inside `{% for customer in customers %}` (such as row-level action buttons), never query the database inside `context_fn` or `visible`. Instead, prefetch the relation in the host view and read the prefetched attribute in **0 queries**:

```python
# crm_core/views.py
customers = Customer.objects.prefetch_related(
    Prefetch(
        "invoices",
        queryset=Invoice.objects.filter(is_paid=False),
        to_attr="unpaid_invoices",  # (1)!
    )
)
```
{ .annotate }

1. Populates `customer.unpaid_invoices` in one batch query in the view before rendering begins.

```python
# billing/ui.py
contribute(
    Contribution(
        id="billing.row_pay_btn",
        slot="crm.customer.list.inline_actions",
        template="billing/partials/slots.html#row_pay_btn",
        permissions=("billing.view_invoice",),
        models=("crm_core.customer",),
        visible=lambda ctx: bool(getattr(ctx["object"], "unpaid_invoices", [])),  # (1)!
    )
)
```
{ .annotate }

1. Evaluates in memory (`0` SQL queries per row), avoiding N+1 queries across large tables.

!!! tip
    In `DEBUG=True`, `render_slot_debug` tracks `state.render_counts[name]` and logs a warning once per request if a slot renders more than `DJSLOTS["MAX_SLOT_RENDERS_PER_REQUEST"]` (default `50`) times.

## Handling `0`-row query results (`[]` → placeholder)

In `RenderMode.LIST` and `RenderMode.AGGREGATE`, returning an empty list `[]` from a query tells `djslots` to skip `SlotSpec.validator` and fall back to `SlotSpec.placeholder` (when `placeholder_in_prod=True` or `?slots=1`):

```python
def _sla_alerts_ctx(_ctx: SlotContext) -> list[dict[str, object]]:
    breaches = SupportTicket.objects.select_related("customer").filter(
        is_open=True, sla_breached=True
    )
    return [
        {"title": f"SLA Breach: {t.customer.name}", "detail": t.subject}
        for t in breaches
    ]
```

## PostgreSQL `transaction.atomic()` savepoints

On PostgreSQL, any failed SQL query inside an outer `transaction.atomic()` block poisons the transaction (`TransactionManagementError`) for subsequent code even if `djslots` catches the exception in `STRICT=False` mode. If a contribution runs fallible SQL inside an atomic view, wrap the query in a savepoint:

```python
from django.db import DatabaseError, transaction

def _safe_telemetry_ctx(ctx: SlotContext) -> dict[str, object]:
    try:
        with transaction.atomic():  # creates a PostgreSQL SAVEPOINT
            return {"count": TelemetryMetric.objects.count()}
    except DatabaseError:
        return {"count": "—"}
```

## Enforcing read-only SQL & query budgets in tests

Use `assert_contribution_contract(..., max_queries=N)` to guarantee a contribution executes **only `SELECT` statements** (writes like `INSERT`/`UPDATE`/`DELETE` fail immediately) and stays within its SQL budget:

```python
from djslots.testing import assert_contribution_contract

html = assert_contribution_contract(
    billing_balance_contrib,
    spec=sidebar_spec,
    user=billing_user,
    object=customer,
    max_queries=1,  # (1)!
)
```
{ .annotate }

1. Fails if `billing_balance_contrib` executes more than `1` SQL query or attempts any DB write.

## Inspecting query counts in `/__djslots__/`

In `DEBUG=True`, `djslots` wraps `context_fn`, `SlotSpec.validator`, and `tpl.render()` with `connection.execute_wrapper(_QueryCounter)` across `ITEM`, `LIST`, and `AGGREGATE` modes, surfacing total SQL queries and timings in `<!--djslots:c ... q=1-->` comments and `/__djslots__/`:

<figure markdown="span">
  ![djslots Inspector showing live SQL query counts, permissions, and batch errors](../assets/demo-inspector-telemetry.png)
  <figcaption>The <code>/__djslots__/</code> Inspector reporting live ORM query counts, required permissions, hidden gate reasons, and isolated batch validator errors.</figcaption>
</figure>
