# Permissions, features, and visibility

Every `Contribution` passes through a **4-stage cheapest-first visibility pipeline** before `context_fn` or template rendering runs.

## The 4 visibility gates

1. **`models=("app_label.model_lower", ...)`** — Checks `ctx.kwargs.get("object")._meta.label_lower` in memory.
2. **`permissions=("app_label.codename", ...)`** — Checks `user._perm_cache` (O(1) fast path when `ModelBackend` is the sole auth backend), active superuser status, `user.has_perm(perm)` (when custom auth backends like `django-rules` or `django-guardian` are configured), or `DJSLOTS["PERMISSION_CHECKER"]`. Memoized per `(perm, object)` on `request._djslots.perm_memo`.
3. **`feature="flag_name"`** — Calls `DJSLOTS["FEATURE_CHECKER"](feature, ctx[, contribution])` or the built-in auto-detecting checker (`waffle`, `django-flags`, `django-constance`, `openfeature-sdk`). Memoized per `(feature, object)` on `request._djslots.feature_memo`.
4. **`visible=lambda ctx: ...`** — Runs custom Python logic against `SlotContext` (object-level permissions, A/B experiment bucketing, domain state).

```mermaid
flowchart LR
    M["1. models"] --> P["2. permissions"]
    P --> F["3. feature"]
    F --> V["4. visible(ctx)"]
```

Evaluating `permissions` **before** `feature` guarantees that unauthorized or anonymous users never trigger remote flag SDK calls or A/B experiment exposure events.

## Built-in defaults & custom hooks

When `DJSLOTS["PERMISSION_CHECKER"]` is `None`:
- If `AUTHENTICATION_BACKENDS` contains only `ModelBackend`, `djslots` uses the O(1) `user._perm_cache` shortcut when populated.
- If additional backends (`rules.permissions.ObjectPermissionBackend`, `guardian.backends.ObjectPermissionBackend`) are present, `djslots` automatically delegates to `user.has_perm(perm)` so third-party permission backends work out of the box.

When `DJSLOTS["FEATURE_CHECKER"]` is `None` and any of `waffle`, `flags`, `constance`, or `openfeature` is installed, `djslots` auto-routes `waffle:<name>`, `switch:<name>`, `sample:<name>`, `flags:<name>`, `constance:<key>`, `of:<flag>`, `!` negation, and bare flag names.

For custom tenant logic or 3-arg contribution-aware checks (e.g. circuit breakers), configure `PERMISSION_CHECKER` and `FEATURE_CHECKER` in `settings.py`:

```python
# settings.py
DJSLOTS = {
    "PERMISSION_CHECKER": "myapp.slots_hooks.has_permission",
    "FEATURE_CHECKER": "myapp.slots_hooks.is_feature_enabled",
}
```

```python
# myapp/slots_hooks.py
from djslots import Contribution, SlotContext

def has_permission(user, perm: str, ctx: SlotContext) -> bool:
    # Object-aware memoization keys by (perm, type(obj), pk) when object= is passed
    tenant = getattr(ctx.request, "tenant", None)
    return user.is_authenticated and user.has_tenant_perm(tenant, perm)

def is_feature_enabled(feature: str, ctx: SlotContext, contribution: Contribution) -> bool:
    # Optional 3rd `contribution` parameter is detected once at startup
    return bool(ctx.request.session.get(feature, True))
```

## Object-level permissions (`django-guardian` & `django-rules`)

Use `Contribution.visible` for per-row object checks so list views can prefetch permissions in a single query:

- **`django-guardian`:** Call `checker.prefetch_perms(objects)` in the host view and check `checker.has_perm(perm, ctx["object"])` inside `visible=`.
- **`django-rules`:** Check `ctx.request.user.has_perm("app.perm", ctx["object"])` inside `visible=`. (Note: if both `rules` and `guardian` are in `AUTHENTICATION_BACKENDS`, match the permission's `app_label` to the object's `app_label` so `guardian` does not raise `WrongAppError` when `rules` returns `False`.)

## Debugging hidden reasons in `/__djslots__/`

When a contribution is hidden in `DEBUG=True`, `/__djslots__/` reports the exact short-circuit reason:

| Status in `/__djslots__/` | Meaning |
|---|---|
| `hidden (MODEL_MISMATCH)` | `ctx.kwargs["object"]` is missing or its `_meta.label_lower` is not in `contribution.models`. |
| `hidden (FEATURE_DISABLED:<flag>)` | `FEATURE_CHECKER` returned `False` for `<flag>`. |
| `hidden (NO_USER)` | `request.user` is missing while `permissions` is non-empty. |
| `hidden (PERMISSION_DENIED:<perm>)` | User is anonymous, inactive, or lacks `<perm>`. |
| `hidden (PREDICATE_FALSE)` | `contribution.visible(ctx)` returned `False`. |

## Live persona & predicate examples (`example_project`)

=== "Superuser (all slots visible)"

    <figure markdown="span">
      ![Superuser dashboard showing all billing, support, and monitoring slots](../assets/demo-dashboard.png)
      <figcaption>With <code>persona=superuser</code> and <code>sla_feature=1</code>, all billing, support, and SLA breach slots render.</figcaption>
    </figure>

=== "Support persona + SLA flag OFF"

    <figure markdown="span">
      ![Support persona with billing hidden and SLA feature disabled](../assets/demo-persona-filtered.png)
      <figcaption>With <code>persona=support&sla_feature=0</code>, billing items hide (<code>PERMISSION_DENIED</code>), SLA items hide (<code>FEATURE_DISABLED</code>), and <code>crm.dashboard.alerts</code> falls back to its production placeholder.</figcaption>
    </figure>

=== "Predicate True (Past Due customer)"

    <figure markdown="span">
      ![Past Due customer header showing live badge from visible predicate](../assets/demo-past-due-badge.png)
      <figcaption>On Harbor Cafe (<code>status="Past Due"</code>), <code>billing.past_due_badge</code> evaluates <code>True</code> and queries the unpaid balance.</figcaption>
    </figure>

=== "Predicate False (Active customer placeholder)"

    <figure markdown="span">
      ![Active customer header showing data-driven + Badge Slot placeholder](../assets/demo-customer-detail.png)
      <figcaption>On Acme Fiber Co. (<code>status="Active"</code>), <code>billing.past_due_badge</code> returns <code>PREDICATE_FALSE</code>, triggering the <code>+ Badge Slot</code> placeholder in <code>?slots=1</code>.</figcaption>
    </figure>
