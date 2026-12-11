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
    _check_aggregate_contract,
    _check_version_and_resolve_template,
    _execute_list_render,
    _normalize_item_batch,
    _validate_item_dict,
    render_slot_debug,
    render_slot_prod,
)
from djslots.versioning import version_matches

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


def _resolve_contract_spec(
    contribution: Contribution,
    spec: SlotSpec | None,
    version: int | None,
) -> SlotSpec | None:
    if spec is not None:
        return spec
    snap = registry._snapshot
    if version is not None:
        return snap.get_spec(contribution.slot, version=version)
    if contribution.version is not None:
        matching = [
            s
            for s in snap.versions_for(contribution.slot)
            if version_matches(s.version, contribution.version)
        ]
        if matching:
            return matching[-1]
    return snap.get_spec(contribution.slot)


def assert_contribution_contract(
    contribution: Contribution,
    *,
    spec: SlotSpec | None = None,
    version: int | None = None,
    request: HttpRequest | None = None,
    user: Any = None,
    max_queries: int = 0,
    **kwargs: Any,
) -> str:
    """Assert a contribution renders cleanly, read-only, within budget, matching its slot spec."""
    target_spec = _resolve_contract_spec(contribution, spec, version)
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
            items = _check_aggregate_contract(contribution, target_spec, ctx)
            validated_items = [
                _validate_item_dict(item, contribution, target_spec.validator) for item in items
            ]
            if not validated_items:
                html = ""
            else:
                tpl = get_template(target_spec.template).template  # type: ignore[attr-defined]
                with context.push(
                    {
                        target_spec.items_key: validated_items,
                        "slot_ctx": ctx,
                        "is_placeholder": False,
                    }
                ):
                    html = str(tpl.render(context))
        else:
            tpl = _check_version_and_resolve_template(contribution, target_spec, contribution.slot)
            raw = contribution.context_fn(ctx) if contribution.context_fn is not None else {}
            items = _normalize_item_batch(raw, contribution)
            parts: list[str] = []
            validator = target_spec.validator if target_spec is not None else None
            for item in items:
                _validate_item_dict(item, contribution, validator)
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
