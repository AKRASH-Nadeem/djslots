# Testing API (`djslots.testing`)

## `build_snapshot(slots=(), contributions=()) -> Snapshot`

Builds an isolated, frozen `Snapshot` from `SlotSpec` and `Contribution` sequences without mutating the startup registry.

## `override_snapshot(snapshot: Snapshot)`

Context manager that temporarily swaps the active `Snapshot` and restores the previous snapshot on exit. Permitted when `DEBUG=True`, under `pytest`, or after calling `enable_testing_mode()`.

## `enable_testing_mode() -> None`

Allows `override_snapshot()` in custom test runners when `DEBUG=False`.

## `render_slot(name, request=None, user=None, **kwargs) -> str`

Renders a slot directly in Python using an optional `HttpRequest` (or `RequestFactory().get("/")`), optional `user` (defaults to `AnonymousUser`), optional `version=<int>` kwarg, and slot `**kwargs`.

## `assert_no_lazy_queries(using="default", max_queries=0)`

Context manager using `connections[using].execute_wrapper` that raises `AssertionError` if more than `max_queries` SQL statements execute inside the block.

## `assert_contribution_contract(contribution, *, spec=None, version=None, request=None, user=None, max_queries=0, **kwargs) -> str`

Validates and renders a single `Contribution` against `spec` (or the active registry's `(contribution.slot, version)`—auto-selecting the highest matching declared version when `version` is omitted and `contribution.version` is set) while asserting:

1. `Contribution.version` matches `spec.version`.
2. `context_fn`, `spec.validator`, and template rendering succeed for `spec.render_mode`.
3. Zero DB write queries (`INSERT`, `UPDATE`, `DELETE`, `CREATE`, `ALTER`, `DROP`, `REPLACE`) execute.
4. Total SQL queries stay within `max_queries`.
