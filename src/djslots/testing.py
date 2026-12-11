"""Testing utilities for djslots."""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from typing import Any

from django.conf import settings
from django.db import connection, connections
from django.http import HttpRequest
from django.template import Context
from django.template.loader import get_template
from django.test import RequestFactory

from djslots import conf, registry
from djslots.contributions import Contribution, SlotContext
from djslots.declarations import RenderMode, SlotSpec
from djslots.render import (
    _check_version_and_resolve_template,
    _execute_list_render,
    _normalize_item_batch,
    render_slot_debug,
    render_slot_prod,
)

_TESTING = False


def enable_testing_mode() -> None:
    """Allow override_snapshot even when DEBUG=False inside a test runner."""
    global _TESTING
    _TESTING = True


@contextmanager
def override_snapshot(snapshot: registry.Snapshot) -> Iterator[registry.Snapshot]:
    """Temporarily swap the frozen registry snapshot (tests only)."""
    if not getattr(settings, "DEBUG", False) and not _TESTING:
        import sys

        if "pytest" not in sys.modules:
            raise RuntimeError(
                "override_snapshot() is only permitted when DEBUG=True or during tests."
            )
    previous = registry.set_snapshot(snapshot)
    try:
        yield snapshot
    finally:
        registry.set_snapshot(previous)


def build_snapshot(
    slots: Sequence[SlotSpec] = (),
    contributions: Sequence[Contribution] = (),
) -> registry.Snapshot:
    """Construct a frozen Snapshot declaratively for unit tests."""
    builder = registry.RegistryBuilder()
    for spec in slots:
        builder.add_slot(spec)
    for c in contributions:
        builder.add_contribution(c)
    return builder.freeze()


def _make_request(request: HttpRequest | None, user: Any) -> HttpRequest:
    if request is None:
        request = RequestFactory().get("/")
    if user is not None:
        request.user = user
    elif not hasattr(request, "user"):
        from django.contrib.auth.models import AnonymousUser

        request.user = AnonymousUser()
    return request


def render_slot(
    name: str,
    request: HttpRequest | None = None,
    user: Any = None,
    **kwargs: Any,
) -> str:
    """Render one slot directly in Python without writing a template."""
    req = _make_request(request, user)
    context = Context({"request": req})
    if conf.DEBUG_OVERLAY:
        return render_slot_debug(context, name, **kwargs)
    return render_slot_prod(context, name, **kwargs)


@contextmanager
def assert_no_lazy_queries(using: str = "default", max_queries: int = 0) -> Iterator[None]:
    """Assert that a block executes at most max_queries queries."""
    conn = connections[using]
    executed: list[str] = []

    def _recorder(execute: Any, sql: str, params: Any, many: bool, context: dict[str, Any]) -> Any:
        executed.append(sql)
        return execute(sql, params, many, context)

    with conn.execute_wrapper(_recorder):
        yield

    if len(executed) > max_queries:
        raise AssertionError(
            f"Expected at most {max_queries} queries, but {len(executed)} were executed:\n"
            + "\n".join(executed)
        )


def assert_contribution_contract(
    contribution: Contribution,
    *,
    spec: SlotSpec | None = None,
    request: HttpRequest | None = None,
    user: Any = None,
    max_queries: int = 0,
    **kwargs: Any,
) -> str:
    """Assert a contribution renders cleanly, read-only, within budget, matching its slot spec."""
    target_spec = spec if spec is not None else registry._snapshot.slots.get(contribution.slot)
    req = _make_request(request, user)
    context = Context({"request": req})
    ctx = SlotContext(
        request=req,
        kwargs=kwargs,
        template_context=context,
        slot_version=target_spec.version if target_spec is not None else 1,
    )

    write_prefixes = ("INSERT", "UPDATE", "DELETE", "CREATE", "ALTER", "DROP", "REPLACE")
    executed: list[str] = []

    def _guard(execute: Any, sql: str, params: Any, many: bool, qctx: dict[str, Any]) -> Any:
        executed.append(sql)
        stripped = sql.lstrip().upper()
        if stripped.startswith(write_prefixes):
            raise AssertionError(
                f"Contribution {contribution.id!r} attempted a DB write during render: {sql}"
            )
        return execute(sql, params, many, qctx)

    with connection.execute_wrapper(_guard):
        if target_spec is not None and target_spec.render_mode == RenderMode.LIST:
            rendered = _execute_list_render(
                contribution, target_spec, ctx, context, contribution.slot
            )
            html = rendered or ""
        elif target_spec is not None and target_spec.render_mode == RenderMode.AGGREGATE:
            if contribution.version is not None:
                from djslots.versioning import version_matches

                if not version_matches(target_spec.version, contribution.version):
                    raise ValueError(
                        f"Contribution {contribution.id!r} version {contribution.version!r} "
                        f"does not match slot {target_spec.name!r} version {target_spec.version}."
                    )
            if contribution.template:
                raise ValueError(
                    f"Contribution {contribution.id!r} cannot specify custom template in "
                    f"AGGREGATE slot {target_spec.name!r}."
                )
            if contribution.context_fn is None:
                raise ValueError(
                    f"Contribution {contribution.id!r} in AGGREGATE slot {target_spec.name!r} "
                    "requires 'context_fn'."
                )
            items = _normalize_item_batch(contribution.context_fn(ctx), contribution)
            for item in items:
                if not isinstance(item, dict):
                    raise TypeError(
                        f"Contribution {contribution.id!r} batch element must be dict, "
                        f"got {type(item).__name__}."
                    )
                if target_spec.validator is not None:
                    target_spec.validator(item)  # type: ignore[arg-type]
            if not items:
                html = ""
            else:
                tpl = get_template(target_spec.template).template  # type: ignore[attr-defined]
                with context.push(
                    {target_spec.items_key: items, "slot_ctx": ctx, "is_placeholder": False}
                ):
                    html = str(tpl.render(context))
        else:
            tpl = _check_version_and_resolve_template(contribution, target_spec, contribution.slot)
            raw = contribution.context_fn(ctx) if contribution.context_fn is not None else {}
            items = _normalize_item_batch(raw, contribution)
            parts: list[str] = []
            for item in items:
                if not isinstance(item, dict):
                    raise TypeError(
                        f"Contribution {contribution.id!r} batch element must be dict, "
                        f"got {type(item).__name__}."
                    )
                if target_spec is not None and target_spec.validator is not None:
                    target_spec.validator(item)  # type: ignore[arg-type]
                with context.push({**item, "slot_ctx": ctx, "is_placeholder": False}):
                    parts.append(str(tpl.render(context)))
            html = "".join(parts)

    if len(executed) > max_queries:
        raise AssertionError(
            f"Contribution {contribution.id!r} executed {len(executed)} queries "
            f"(budget: {max_queries}): {executed}"
        )

    assert isinstance(html, str), f"Expected str output, got {type(html).__name__}"
    return html
