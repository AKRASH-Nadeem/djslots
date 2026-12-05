"""Rendering engine for djslots (Strategy B, failure isolation, DEBUG overlay)."""

from __future__ import annotations

import logging
import time
from collections import deque
from collections.abc import Callable
from typing import Any

from django.db import connection
from django.template import Context
from django.template.loader import get_template
from django.templatetags.static import static
from django.utils.html import conditional_escape, format_html
from django.utils.safestring import SafeString, mark_safe

from djslots import conf, registry
from djslots.contributions import (
    CallableContribution,
    Contribution,
    SlotContext,
    TemplateContribution,
)
from djslots.signals import contribution_failed
from djslots.visibility import DebugRenderEvent, explain_visibility, get_request_state, is_visible

logger = logging.getLogger("djslots")

# DEBUG-only ring buffer of recent renders for the /__djslots__/ inspector.
_DEBUG_RING_BUFFER: deque[DebugRenderEvent] = deque(maxlen=200)


def get_debug_events() -> list[DebugRenderEvent]:
    """Return a snapshot of recent DEBUG render events."""
    return list(_DEBUG_RING_BUFFER)


def clear_debug_events() -> None:
    """Clear the DEBUG render event ring buffer."""
    _DEBUG_RING_BUFFER.clear()


class _QueryCounter:
    """Lightweight DB query counter using Django's connection.execute_wrapper."""

    __slots__ = ("count",)

    def __init__(self) -> None:
        self.count = 0

    def __call__(
        self,
        execute: Callable[..., Any],
        sql: str,
        params: Any,
        many: bool,
        context: dict[str, Any],
    ) -> Any:
        self.count += 1
        return execute(sql, params, many, context)


def _render_single_contribution(
    contribution: Contribution,
    ctx: SlotContext,
    template_context: Context,
    slot_name: str,
) -> str:
    if isinstance(contribution, TemplateContribution):
        tpl = get_template(contribution.template).template  # type: ignore[attr-defined]
        extra = contribution.context_fn(ctx) if contribution.context_fn else {}
        pushed = {**extra, "slot_ctx": ctx}
        with template_context.push(pushed):
            return str(tpl.render(template_context))

    if isinstance(contribution, CallableContribution):
        result = contribution.render(ctx)
        if not isinstance(result, SafeString):
            if conf.DEBUG:
                raise TypeError(
                    f"CallableContribution {contribution.id!r} must return SafeString, "
                    f"got {type(result).__name__}."
                )
            logger.warning(
                "CallableContribution %s returned non-SafeString %s; escaping output.",
                contribution.id,
                type(result).__name__,
                extra={
                    "slot": slot_name,
                    "contribution_id": contribution.id,
                    "app": contribution.id.split(".", 1)[0],
                    "duration_ms": 0.0,
                },
            )
            return str(conditional_escape(result))
        return str(result)

    return ""


def _render_with_boundary(
    contribution: Contribution,
    ctx: SlotContext,
    template_context: Context,
    slot_name: str,
) -> tuple[str, str]:
    """Render one contribution inside the failure boundary. Returns (html, error_str)."""
    try:
        html = _render_single_contribution(contribution, ctx, template_context, slot_name)
        return html, ""
    except Exception as exc:
        if conf.STRICT:
            raise
        logger.exception(
            "Contribution %s failed in slot %s",
            contribution.id,
            slot_name,
            extra={
                "slot": slot_name,
                "contribution_id": contribution.id,
                "app": contribution.id.split(".", 1)[0],
                "duration_ms": 0.0,
            },
        )
        contribution_failed.send(
            sender=type(contribution),
            contribution=contribution,
            slot=slot_name,
            exc=exc,
            request=ctx.request,
        )
        error_label = f"{type(exc).__name__}: {exc}"
        if conf.DEBUG:
            box = str(
                format_html(
                    '<div class="djslots-error" data-djslots-id="{}" '
                    'style="border:2px solid #dc2626;background:#fef2f2;color:#991b1b;'
                    'padding:8px;margin:4px 0;font-family:monospace;font-size:12px;">'
                    "<strong>djslots error</strong> in <code>{}</code>: {}"
                    "</div>",
                    contribution.id,
                    contribution.id,
                    error_label,
                )
            )
            return box, error_label
        return "", error_label


def _render_placeholder(
    placeholder: str | Callable[..., SafeString],
    ctx: SlotContext,
    template_context: Context,
    slot_name: str,
) -> str:
    try:
        if callable(placeholder):
            result = placeholder(ctx)
            if not isinstance(result, SafeString):
                if conf.DEBUG:
                    raise TypeError(
                        f"Placeholder for slot {slot_name!r} must return SafeString, "
                        f"got {type(result).__name__}."
                    )
                return str(conditional_escape(result))
            return str(result)
        tpl = get_template(placeholder).template  # type: ignore[attr-defined]
        with template_context.push({"slot_ctx": ctx}):
            return str(tpl.render(template_context))
    except Exception:
        if conf.STRICT:
            raise
        logger.exception("Placeholder failed for slot %s", slot_name)
        return ""


def _is_overlay_active(request: Any) -> bool:
    get_params = getattr(request, "GET", None)
    slots_param = get_params.get("slots") if get_params is not None else None
    cookies = getattr(request, "COOKIES", {})
    cookie_val = cookies.get("djslots_overlay")
    if slots_param == "0":
        return False
    return slots_param == "1" or cookie_val == "1"


def render_slot_prod(context: Context, name: str, **kwargs: Any) -> str:
    """Production hot-path slot renderer: zero overlay, zero debug overhead."""
    placeholder_kw = kwargs.pop("placeholder", None)
    contributions = registry._snapshot.by_slot.get(name, ())
    request = context["request"]
    ctx = SlotContext(request=request, kwargs=kwargs, template_context=context)

    out: list[str] = []
    for c in contributions:
        if not isinstance(c, (TemplateContribution, CallableContribution)):
            continue
        if not is_visible(c, ctx):
            continue
        html, _ = _render_with_boundary(c, ctx, context, name)
        if html:
            out.append(html)

    if not out:
        spec = registry._snapshot.slots.get(name)
        if spec is not None and spec.placeholder_in_prod:
            placeholder = placeholder_kw or spec.placeholder
            if placeholder:
                return mark_safe(_render_placeholder(placeholder, ctx, context, name))
        return ""
    return mark_safe("".join(out))


def _maybe_overlay_script(request: Any) -> str:
    """Inject overlay.js once per request if ?slots=1 or djslots_overlay cookie is set."""
    is_htmx = getattr(request, "htmx", False) or (
        getattr(request, "headers", {}).get("HX-Request") == "true"
    )
    if is_htmx:
        return ""
    state = get_request_state(request)
    if state.overlay_script_injected:
        return ""

    if not _is_overlay_active(request):
        return ""

    state.overlay_script_injected = True
    src = static("djslots/overlay.js")
    nonce = getattr(request, "csp_nonce", None)
    if nonce:
        return str(format_html('<script src="{}" nonce="{}" defer></script>', src, nonce))
    return str(format_html('<script src="{}" defer></script>', src))


def render_slot_debug(context: Context, name: str, **kwargs: Any) -> str:
    """DEBUG slot renderer: emits overlay comments, timing, query counts, N+1 guard."""
    request = context.get("request")
    if request is None:
        return render_slot_prod(context, name, **kwargs)

    placeholder_kw = kwargs.pop("placeholder", None)

    state = get_request_state(request)
    count = state.render_counts.get(name, 0) + 1
    state.render_counts[name] = count
    if count > conf.MAX_SLOT_RENDERS_PER_REQUEST and name not in state.n_plus_one_warned:
        state.n_plus_one_warned.add(name)
        logger.warning(
            "Slot %r rendered %d times in one request; slot is likely inside a loop — "
            "use {%% slot_items %%} with data kinds.",
            name,
            count,
        )

    spec = registry._snapshot.slots.get(name)
    if spec is not None and spec.context:
        for key, expected_type in spec.context.items():
            val = kwargs.get(key)
            if val is not None and not isinstance(val, expected_type):
                logger.warning(
                    "Slot %r kwarg %r expected %s, got %s.",
                    name,
                    key,
                    expected_type.__name__,
                    type(val).__name__,
                )

    contributions = registry._snapshot.by_slot.get(name, ())
    renderable = [
        c for c in contributions if isinstance(c, (TemplateContribution, CallableContribution))
    ]
    ctx = SlotContext(request=request, kwargs=kwargs, template_context=context)

    rendered_parts: list[str] = []
    visible_ids: list[str] = []
    visible_count = 0

    for c in renderable:
        visible, reasons = explain_visibility(c, ctx)
        if not visible:
            _DEBUG_RING_BUFFER.append(
                DebugRenderEvent(
                    slot=name,
                    contribution_id=c.id,
                    weight=c.weight,
                    visible=False,
                    reasons=reasons,
                )
            )
            continue

        visible_count += 1
        visible_ids.append(c.id)
        counter = _QueryCounter()
        t0 = time.perf_counter()
        with connection.execute_wrapper(counter):
            html, err = _render_with_boundary(c, ctx, context, name)
        duration_ms = (time.perf_counter() - t0) * 1000.0

        _DEBUG_RING_BUFFER.append(
            DebugRenderEvent(
                slot=name,
                contribution_id=c.id,
                weight=c.weight,
                visible=True,
                reasons=(),
                duration_ms=duration_ms,
                queries=counter.count,
                error=err,
            )
        )
        rendered_parts.append(
            f'<!--djslots:c id="{c.id}" w={c.weight} ms={duration_ms:.2f} q={counter.count}-->'
            f"{html}"
            "<!--djslots:/c-->"
        )

    is_empty = visible_count == 0
    if is_empty:
        placeholder = placeholder_kw or (spec.placeholder if spec is not None else "")
        if placeholder and (_is_overlay_active(request) or (spec and spec.placeholder_in_prod)):
            ph_html = _render_placeholder(placeholder, ctx, context, name)
            if ph_html:
                rendered_parts.append(f'<!--djslots:c placeholder="1"-->{ph_html}<!--djslots:/c-->')

    script_tag = _maybe_overlay_script(request)
    ids_attr = ",".join(visible_ids)
    start_comment = (
        f'<!--djslots:start name="{name}" visible={visible_count} '
        f'registered={len(renderable)} empty={1 if is_empty else 0} ids="{ids_attr}"-->'
    )
    end_comment = "<!--djslots:end-->"
    return mark_safe(f"{script_tag}{start_comment}{''.join(rendered_parts)}{end_comment}")
