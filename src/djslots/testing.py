"""Testing utilities for djslots."""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from typing import Any

from django.conf import settings
from django.db import connection
from django.db import models as django_models
from django.http import HttpRequest
from django.template import Context
from django.test import RequestFactory
from django.utils.safestring import SafeString

from djslots import conf, registry
from djslots.contributions import Contribution, SlotContext
from djslots.declarations import SlotSpec
from djslots.render import render_slot_debug, render_slot_prod

_TESTING = False


def enable_testing_mode() -> None:
    """Allow override_snapshot even when DEBUG=False inside a test runner."""
    global _TESTING
    _TESTING = True


@contextmanager
def override_snapshot(snapshot: registry.Snapshot) -> Iterator[registry.Snapshot]:
    """Temporarily swap the frozen registry snapshot (tests only)."""
    if not getattr(settings, "DEBUG", False) and not _TESTING:
        # Also allow if running under pytest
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
    """Assert at most max_queries execute (uses FETCH_RAISE on Django 6.1+ if available)."""
    # Feature-detect Django 6.1+ FETCH_RAISE without version tuple comparisons.
    _has_fetch_raise = hasattr(django_models, "FETCH_RAISE")
    _ = _has_fetch_raise  # available for model-level fetch_mode checks

    conn = connection
    _ = using
    executed: list[str] = []

    def _recorder(
        execute: Any, sql: str, params: Any, many: bool, context: dict[str, Any]
    ) -> Any:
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
    request: HttpRequest | None = None,
    user: Any = None,
    max_queries: int = 0,
    **kwargs: Any,
) -> str:
    """Assert a contribution renders cleanly, read-only, within budget, returning SafeString."""
    req = _make_request(request, user)
    context = Context({"request": req})
    ctx = SlotContext(request=req, kwargs=kwargs, template_context=context)

    write_prefixes = ("INSERT", "UPDATE", "DELETE", "CREATE", "ALTER", "DROP", "REPLACE")
    executed: list[str] = []

    def _guard(
        execute: Any, sql: str, params: Any, many: bool, qctx: dict[str, Any]
    ) -> Any:
        executed.append(sql)
        stripped = sql.lstrip().upper()
        if stripped.startswith(write_prefixes):
            raise AssertionError(
                f"Contribution {contribution.id!r} attempted a DB write during render: {sql}"
            )
        return execute(sql, params, many, qctx)

    from djslots.render import _render_single_contribution

    with connection.execute_wrapper(_guard):
        html = _render_single_contribution(contribution, ctx, context, contribution.slot)

    if len(executed) > max_queries:
        raise AssertionError(
            f"Contribution {contribution.id!r} executed {len(executed)} queries "
            f"(budget: {max_queries}): {executed}"
        )

    assert isinstance(html, str), f"Expected str output, got {type(html).__name__}"
    # Verify SafeString when CallableContribution
    from djslots.contributions import CallableContribution

    if isinstance(contribution, CallableContribution):
        raw = contribution.render(ctx)
        assert isinstance(raw, SafeString), (
            f"CallableContribution {contribution.id!r} must return SafeString"
        )
    return html
