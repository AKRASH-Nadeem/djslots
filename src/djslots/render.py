"""Rendering engine for djslots (ITEM, LIST, AGGREGATE modes, failure isolation, DEBUG overlay)."""

from __future__ import annotations

import itertools
import logging
import time
from collections import deque
from collections.abc import Callable
from html import escape
from typing import Any

import django
from django.db import connection
from django.template import Context
from django.template.loader import get_template
from django.templatetags.static import static
from django.utils.html import format_html
from django.utils.safestring import mark_safe

from djslots import conf, registry
from djslots.contributions import Contribution, SlotContext
from djslots.declarations import RenderMode, SlotSpec, Stability
from djslots.signals import contribution_failed
from djslots.versioning import validate_slot_version, version_matches
from djslots.visibility import DebugRenderEvent, explain_visibility, get_request_state, is_visible

logger = logging.getLogger("djslots")

# DEBUG-only ring buffer of recent renders for the /__djslots__/ inspector.
_DEBUG_RING_BUFFER: deque[DebugRenderEvent] = deque(maxlen=200)
_RENDER_SEQ_COUNTER = itertools.count(1)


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


def _format_debug_error_box(cid: str, error_label: str) -> str:
    return str(
        format_html(
            '<div class="djslots-error" data-djslots-id="{}" '
            'style="border:2px solid #dc2626;background:#fef2f2;color:#991b1b;'
            'padding:8px;margin:4px 0;font-family:monospace;font-size:12px;">'
            "<strong>djslots error</strong> in <code>{}</code>: {}"
            "</div>",
            cid,
            cid,
            error_label,
        )
    )


def _handle_failure(
    contribution: Contribution,
    ctx: SlotContext,
    slot_name: str,
    exc: Exception,
) -> tuple[str, str]:
    """Handle a contribution failure inside the boundary. Returns (html, error_label)."""
    if conf.STRICT:
        raise exc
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
        return _format_debug_error_box(contribution.id, error_label), error_label
    return "", error_label


def _load_template(template_name: str) -> Any:
    if "#" in template_name and django.VERSION < (6, 0):
        raise ValueError(
            f"Template string {template_name!r} contains '#': "
            "partial addressing requires Django >= 6.0."
        )
    return get_template(template_name).template  # type: ignore[attr-defined]


def _check_version_and_resolve_template(
    contribution: Contribution,
    spec: SlotSpec | None,
    slot_name: str,
    template_override: str | None = None,
) -> Any:
    """Validate contract version & template policy, then load the Django Template."""
    if (
        spec is not None
        and contribution.version is not None
        and not version_matches(spec.version, contribution.version)
    ):
        raise ValueError(
            f"Contribution {contribution.id!r} version constraint {contribution.version!r} "
            f"does not match slot {spec.name!r} version {spec.version}."
        )

    if contribution.template and spec is not None and not spec.allow_custom_template:
        raise ValueError(
            f"Contribution {contribution.id!r} specifies custom template "
            f"{contribution.template!r}, which is disallowed by slot {spec.name!r}."
        )

    effective_template = (
        contribution.template or template_override or (spec.template if spec is not None else "")
    )
    if not effective_template:
        raise ValueError(
            f"Contribution {contribution.id!r} in slot {slot_name!r} has no template "
            "and the slot is undeclared."
        )

    return _load_template(effective_template)


def _validate_item_dict(
    item: Any,
    contribution: Contribution,
    validator: Any,
) -> dict[str, Any]:
    """Validate that an ITEM/AGGREGATE batch element is a dict and passes spec.validator."""
    if not isinstance(item, dict):
        raise TypeError(
            f"Contribution {contribution.id!r} batch element must be dict, "
            f"got {type(item).__name__}."
        )
    if validator is not None:
        validator(item)
    return item


def _check_aggregate_contract(
    contribution: Contribution,
    spec: SlotSpec,
    ctx: SlotContext,
) -> list[Any]:
    """Validate AGGREGATE slot contract and return normalized item batch."""
    if contribution.version is not None and not version_matches(spec.version, contribution.version):
        raise ValueError(
            f"Contribution {contribution.id!r} version constraint {contribution.version!r} "
            f"does not match slot {spec.name!r} version {spec.version}."
        )
    if contribution.template:
        raise ValueError(
            f"Contribution {contribution.id!r} cannot specify custom template "
            f"{contribution.template!r} in AGGREGATE slot {spec.name!r}."
        )
    if contribution.context_fn is None:
        raise ValueError(
            f"Contribution {contribution.id!r} in AGGREGATE slot {spec.name!r} "
            "requires 'context_fn'."
        )
    return _normalize_item_batch(contribution.context_fn(ctx), contribution)


def _normalize_item_batch(raw: Any, contribution: Contribution) -> list[Any]:
    """Normalize a context_fn return value into a list for ITEM/AGGREGATE modes."""
    if isinstance(raw, dict):
        return [raw]
    if isinstance(raw, list):
        return raw
    raise TypeError(
        f"Contribution {contribution.id!r} context_fn must return dict or list[dict], "
        f"got {type(raw).__name__}."
    )


def _render_item_mode_contribution(
    contribution: Contribution,
    spec: SlotSpec | None,
    ctx: SlotContext,
    template_context: Context,
    slot_name: str,
    *,
    template_override: str | None = None,
    measure_debug: bool,
) -> list[tuple[str, float, int, str]]:
    """Render one ITEM-mode contribution. Returns list of (html, ms, queries, err)."""
    preflight_ms = 0.0
    preflight_queries = 0
    if measure_debug:
        preflight_counter = _QueryCounter()
        t_preflight = time.perf_counter()
        try:
            with connection.execute_wrapper(preflight_counter):
                tpl = _check_version_and_resolve_template(
                    contribution, spec, slot_name, template_override=template_override
                )
                raw = contribution.context_fn(ctx) if contribution.context_fn is not None else {}
                items = _normalize_item_batch(raw, contribution)
            preflight_ms = (time.perf_counter() - t_preflight) * 1000.0
            preflight_queries = preflight_counter.count
        except Exception as exc:
            preflight_ms = (time.perf_counter() - t_preflight) * 1000.0
            html, err = _handle_failure(contribution, ctx, slot_name, exc)
            return [(html, preflight_ms, preflight_counter.count, err)] if (html or err) else []
    else:
        try:
            tpl = _check_version_and_resolve_template(
                contribution, spec, slot_name, template_override=template_override
            )
            raw = contribution.context_fn(ctx) if contribution.context_fn is not None else {}
            items = _normalize_item_batch(raw, contribution)
        except Exception as exc:
            html, err = _handle_failure(contribution, ctx, slot_name, exc)
            return [(html, 0.0, 0, err)] if (html or err) else []

    if not items:
        return []

    validator = spec.validator if spec is not None else None
    results: list[tuple[str, float, int, str]] = []
    for idx, item in enumerate(items):
        extra_ms = preflight_ms if idx == 0 else 0.0
        extra_q = preflight_queries if idx == 0 else 0
        if measure_debug:
            counter = _QueryCounter()
            t0 = time.perf_counter()
            try:
                with connection.execute_wrapper(counter):
                    _validate_item_dict(item, contribution, validator)
                    with template_context.push({**item, "slot_ctx": ctx, "is_placeholder": False}):
                        rendered = str(tpl.render(template_context))
                duration_ms = (time.perf_counter() - t0) * 1000.0 + extra_ms
                results.append((rendered, duration_ms, counter.count + extra_q, ""))
            except Exception as exc:
                duration_ms = (time.perf_counter() - t0) * 1000.0 + extra_ms
                html, err = _handle_failure(contribution, ctx, slot_name, exc)
                results.append((html, duration_ms, counter.count + extra_q, err))
        else:
            try:
                _validate_item_dict(item, contribution, validator)
                with template_context.push({**item, "slot_ctx": ctx, "is_placeholder": False}):
                    rendered = str(tpl.render(template_context))
                results.append((rendered, 0.0, 0, ""))
            except Exception as exc:
                html, err = _handle_failure(contribution, ctx, slot_name, exc)
                if html or err:
                    results.append((html, 0.0, 0, err))
    return results


def _render_list_mode_contribution(
    contribution: Contribution,
    spec: SlotSpec,
    ctx: SlotContext,
    template_context: Context,
    slot_name: str,
    *,
    template_override: str | None = None,
    measure_debug: bool,
) -> tuple[str, float, int, str] | None:
    """Render one LIST-mode contribution. Returns (html, ms, queries, err) or None if empty."""
    counter = _QueryCounter() if measure_debug else None
    t0 = time.perf_counter() if measure_debug else 0.0
    try:
        if counter is not None:
            with connection.execute_wrapper(counter):
                html = _execute_list_render(
                    contribution,
                    spec,
                    ctx,
                    template_context,
                    slot_name,
                    template_override=template_override,
                )
        else:
            html = _execute_list_render(
                contribution,
                spec,
                ctx,
                template_context,
                slot_name,
                template_override=template_override,
            )
        if html is None:
            return None
        duration_ms = (time.perf_counter() - t0) * 1000.0 if measure_debug else 0.0
        return (html, duration_ms, counter.count if counter else 0, "")
    except Exception as exc:
        duration_ms = (time.perf_counter() - t0) * 1000.0 if measure_debug else 0.0
        html, err = _handle_failure(contribution, ctx, slot_name, exc)
        return (html, duration_ms, counter.count if counter else 0, err)


def _execute_list_render(
    contribution: Contribution,
    spec: SlotSpec,
    ctx: SlotContext,
    template_context: Context,
    slot_name: str,
    *,
    template_override: str | None = None,
) -> str | None:
    tpl = _check_version_and_resolve_template(
        contribution, spec, slot_name, template_override=template_override
    )
    if contribution.context_fn is None:
        raise ValueError(
            f"Contribution {contribution.id!r} in LIST slot {spec.name!r} requires 'context_fn'."
        )
    raw = contribution.context_fn(ctx)
    if not isinstance(raw, list):
        raise TypeError(
            f"Contribution {contribution.id!r} in LIST slot {spec.name!r} must return list[dict], "
            f"got {type(raw).__name__}."
        )
    if not raw:
        return None
    for el in raw:
        if not isinstance(el, dict):
            raise TypeError(
                f"Contribution {contribution.id!r} LIST element must be dict, "
                f"got {type(el).__name__}."
            )
    if spec.validator is not None:
        spec.validator(raw)  # type: ignore[arg-type]
    with template_context.push({spec.items_key: raw, "slot_ctx": ctx, "is_placeholder": False}):
        return str(tpl.render(template_context))


def _collect_aggregate_items(
    contribution: Contribution,
    spec: SlotSpec,
    ctx: SlotContext,
    slot_name: str,
) -> tuple[list[dict[str, Any]], list[str], str]:
    """Collect and validate items for one contribution in AGGREGATE mode."""
    try:
        items = _check_aggregate_contract(contribution, spec, ctx)
    except Exception as exc:
        html, err = _handle_failure(contribution, ctx, slot_name, exc)
        return [], ([html] if html else []), err

    valid_items: list[dict[str, Any]] = []
    error_boxes: list[str] = []
    last_err = ""
    validator = spec.validator
    for item in items:
        try:
            valid_items.append(_validate_item_dict(item, contribution, validator))
        except Exception as exc:
            html, err = _handle_failure(contribution, ctx, slot_name, exc)
            if html:
                error_boxes.append(html)
            last_err = err
    return valid_items, error_boxes, last_err


def _render_data_placeholder(
    spec: SlotSpec,
    template_override: str | None,
    ctx: SlotContext,
    template_context: Context,
    slot_name: str,
) -> str:
    """Render data-driven placeholder through the slot's template, bypassing spec.validator."""
    if spec.placeholder is None:
        return ""
    ph_ctx = SlotContext(
        request=ctx.request,
        kwargs=ctx.kwargs,
        template_context=ctx.template_context,
        slot_version=ctx.slot_version,
        is_placeholder=True,
    )
    try:
        raw = spec.placeholder(ph_ctx) if callable(spec.placeholder) else spec.placeholder
        if raw is None:
            return ""
        tpl = _load_template(template_override or spec.template)
        if spec.render_mode in (RenderMode.LIST, RenderMode.AGGREGATE):
            if not isinstance(raw, list) or not all(isinstance(el, dict) for el in raw):
                raise TypeError(
                    f"Placeholder for {spec.render_mode.value} slot {slot_name!r} "
                    f"must be list[dict], got {type(raw).__name__}."
                )
            if not raw:
                return ""
            with template_context.push(
                {spec.items_key: raw, "slot_ctx": ph_ctx, "is_placeholder": True}
            ):
                return str(tpl.render(template_context))

        items = [raw] if isinstance(raw, dict) else raw
        if not isinstance(items, list) or not all(isinstance(el, dict) for el in items):
            raise TypeError(
                f"Placeholder for item slot {slot_name!r} must be dict or list[dict], "
                f"got {type(raw).__name__}."
            )
        if not items:
            return ""
        parts: list[str] = []
        for item in items:
            with template_context.push({**item, "slot_ctx": ph_ctx, "is_placeholder": True}):
                parts.append(str(tpl.render(template_context)))
        return "".join(parts)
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


def _resolve_slot_for_render(
    snap: registry.Snapshot,
    name: str,
    version_kw: Any,
) -> tuple[SlotSpec | None, tuple[Contribution, ...], bool]:
    """Resolve (spec, contributions, version_missing) for a slot tag call."""
    if version_kw is not None:
        try:
            ver = validate_slot_version(version_kw)
        except ValueError:
            if conf.STRICT:
                raise
            logger.exception("Invalid version %r for slot %r.", version_kw, name)
            return None, (), True
        spec = snap.get_spec(name, version=ver)
        if spec is None:
            if conf.STRICT:
                raise ValueError(f"Slot {name!r} has no declared version {ver}.")
            logger.warning("Slot %r has no declared version %d.", name, ver)
            return None, (), True
        return spec, snap.get_contributions(name, version=ver), False
    return snap.get_spec(name), snap.get_contributions(name), False


def render_slot_prod(context: Context, name: str, **kwargs: Any) -> str:
    """Production hot-path slot renderer: zero overlay, zero debug overhead."""
    template_kw: str | None = kwargs.pop("template", None)
    version_kw: Any = kwargs.pop("version", None)
    snap = registry._snapshot
    spec, contributions, version_missing = _resolve_slot_for_render(snap, name, version_kw)
    if version_missing:
        return ""
    request = context["request"]
    ctx = SlotContext(
        request=request,
        kwargs=kwargs,
        template_context=context,
        slot_version=spec.version if spec is not None else 1,
    )

    out: list[str] = []
    if spec is not None and spec.render_mode == RenderMode.AGGREGATE:
        aggregated: list[dict[str, Any]] = []
        for c in contributions:
            if not is_visible(c, ctx):
                continue
            items, _boxes, _err = _collect_aggregate_items(c, spec, ctx, name)
            aggregated.extend(items)
        if aggregated:
            try:
                tpl = _load_template(template_kw or spec.template)
                with context.push(
                    {spec.items_key: aggregated, "slot_ctx": ctx, "is_placeholder": False}
                ):
                    rendered = str(tpl.render(context))
                if rendered:
                    out.append(rendered)
            except Exception:
                if conf.STRICT:
                    raise
                logger.exception("AGGREGATE template failed for slot %s", name)
    elif spec is not None and spec.render_mode == RenderMode.LIST:
        for c in contributions:
            if not is_visible(c, ctx):
                continue
            res = _render_list_mode_contribution(
                c, spec, ctx, context, name, template_override=template_kw, measure_debug=False
            )
            if res is not None and res[0]:
                out.append(res[0])
    else:
        for c in contributions:
            if not is_visible(c, ctx):
                continue
            for html, _ms, _q, _err in _render_item_mode_contribution(
                c, spec, ctx, context, name, template_override=template_kw, measure_debug=False
            ):
                if html:
                    out.append(html)

    if not out:
        if spec is not None and spec.placeholder_in_prod and spec.placeholder is not None:
            ph_html = _render_data_placeholder(spec, template_kw, ctx, context, name)
            if ph_html:
                return mark_safe(ph_html)
        return ""
    return mark_safe("".join(out))


def _maybe_overlay_script(request: Any) -> str:
    """Inject overlay.js once per request if ?slots=1, cookie is set, or ?slots=0 clears cookie."""
    is_htmx = getattr(request, "htmx", False) or (
        getattr(request, "headers", {}).get("HX-Request") == "true"
    )
    if is_htmx:
        return ""
    state = get_request_state(request)
    if state.overlay_script_injected:
        return ""

    get_params = getattr(request, "GET", None)
    slots_param = get_params.get("slots") if get_params is not None else None
    cookie_val = getattr(request, "COOKIES", {}).get("djslots_overlay")
    should_clear_cookie = slots_param == "0" and cookie_val == "1"

    if not _is_overlay_active(request) and not should_clear_cookie:
        return ""

    state.overlay_script_injected = True
    src = static("djslots/overlay.js")
    nonce = getattr(request, "csp_nonce", None)
    if nonce:
        return str(format_html('<script src="{}" nonce="{}" defer></script>', src, nonce))
    return str(format_html('<script src="{}" defer></script>', src))


def render_slot_debug(context: Context, name: str, **kwargs: Any) -> str:
    """DEBUG slot renderer: emits overlay comments, timing, query counts, N+1 & alias guards."""
    request = context.get("request")
    if request is None:
        return render_slot_prod(context, name, **kwargs)

    template_kw: str | None = kwargs.pop("template", None)
    version_kw: Any = kwargs.pop("version", None)

    state = get_request_state(request)
    count = state.render_counts.get(name, 0) + 1
    state.render_counts[name] = count
    if count > conf.MAX_SLOT_RENDERS_PER_REQUEST and name not in state.n_plus_one_warned:
        state.n_plus_one_warned.add(name)
        logger.warning(
            "Slot %r rendered %d times in one request; slot is likely inside a loop.",
            name,
            count,
        )

    snap = registry._snapshot
    spec, contributions, version_missing = _resolve_slot_for_render(snap, name, version_kw)
    if version_missing:
        return ""
    canonical_name = snap.alias_to_canonical.get(name)
    if canonical_name is not None and name not in state.alias_warned:
        state.alias_warned.add(name)
        logger.warning(
            "Template renders slot via deprecated alias %r; use %r instead.",
            name,
            canonical_name,
        )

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

    ctx = SlotContext(
        request=request,
        kwargs=kwargs,
        template_context=context,
        slot_version=spec.version if spec is not None else 1,
    )

    rendered_parts: list[str] = []
    visible_ids: list[str] = []
    visible_count = 0

    if spec is not None and spec.render_mode == RenderMode.AGGREGATE:
        aggregated: list[dict[str, Any]] = []
        for c in contributions:
            visible, reasons = explain_visibility(c, ctx)
            if not visible:
                _DEBUG_RING_BUFFER.append(
                    DebugRenderEvent(
                        slot=name,
                        contribution_id=c.id,
                        weight=c.weight,
                        visible=False,
                        reasons=reasons,
                        slot_version=ctx.slot_version,
                    )
                )
                continue
            visible_count += 1
            visible_ids.append(c.id)
            counter = _QueryCounter()
            t0 = time.perf_counter()
            with connection.execute_wrapper(counter):
                items, boxes, err = _collect_aggregate_items(c, spec, ctx, name)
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
                    slot_version=ctx.slot_version,
                )
            )
            aggregated.extend(items)
            for box in boxes:
                rendered_parts.append(
                    f'<!--djslots:c id="{c.id}" w={c.weight} ms={duration_ms:.2f} '
                    f"q={counter.count}-->{box}<!--djslots:/c-->"
                )
        if aggregated:
            counter = _QueryCounter()
            t0 = time.perf_counter()
            try:
                with connection.execute_wrapper(counter):
                    tpl = _load_template(template_kw or spec.template)
                    with context.push(
                        {spec.items_key: aggregated, "slot_ctx": ctx, "is_placeholder": False}
                    ):
                        agg_html = str(tpl.render(context))
                duration_ms = (time.perf_counter() - t0) * 1000.0
                rendered_parts.append(
                    f'<!--djslots:c mode="aggregate" items={len(aggregated)} '
                    f"ms={duration_ms:.2f} q={counter.count}-->"
                    f"{agg_html}"
                    "<!--djslots:/c-->"
                )
            except Exception as exc:
                if conf.STRICT:
                    raise
                logger.exception("AGGREGATE template failed for slot %s", name)
                rendered_parts.append(
                    f'<!--djslots:c mode="aggregate"-->'
                    f"{_format_debug_error_box(name, f'{type(exc).__name__}: {exc}')}"
                    "<!--djslots:/c-->"
                )
    elif spec is not None and spec.render_mode == RenderMode.LIST:
        for c in contributions:
            visible, reasons = explain_visibility(c, ctx)
            if not visible:
                _DEBUG_RING_BUFFER.append(
                    DebugRenderEvent(
                        slot=name,
                        contribution_id=c.id,
                        weight=c.weight,
                        visible=False,
                        reasons=reasons,
                        slot_version=ctx.slot_version,
                    )
                )
                continue
            res = _render_list_mode_contribution(
                c, spec, ctx, context, name, template_override=template_kw, measure_debug=True
            )
            if res is None:
                continue
            html, duration_ms, qcount, err = res
            visible_count += 1
            visible_ids.append(c.id)
            _DEBUG_RING_BUFFER.append(
                DebugRenderEvent(
                    slot=name,
                    contribution_id=c.id,
                    weight=c.weight,
                    visible=True,
                    reasons=(),
                    duration_ms=duration_ms,
                    queries=qcount,
                    error=err,
                    slot_version=ctx.slot_version,
                )
            )
            rendered_parts.append(
                f'<!--djslots:c id="{c.id}" w={c.weight} ms={duration_ms:.2f} q={qcount}-->'
                f"{html}"
                "<!--djslots:/c-->"
            )
    else:
        for c in contributions:
            visible, reasons = explain_visibility(c, ctx)
            if not visible:
                _DEBUG_RING_BUFFER.append(
                    DebugRenderEvent(
                        slot=name,
                        contribution_id=c.id,
                        weight=c.weight,
                        visible=False,
                        reasons=reasons,
                        slot_version=ctx.slot_version,
                    )
                )
                continue
            item_results = _render_item_mode_contribution(
                c, spec, ctx, context, name, template_override=template_kw, measure_debug=True
            )
            if not item_results:
                continue
            visible_count += 1
            visible_ids.append(c.id)
            seq = next(_RENDER_SEQ_COUNTER)
            for html, duration_ms, qcount, err in item_results:
                _DEBUG_RING_BUFFER.append(
                    DebugRenderEvent(
                        slot=name,
                        contribution_id=c.id,
                        weight=c.weight,
                        visible=True,
                        reasons=(),
                        duration_ms=duration_ms,
                        queries=qcount,
                        error=err,
                        render_seq=seq,
                        slot_version=ctx.slot_version,
                    )
                )
                rendered_parts.append(
                    f'<!--djslots:c id="{c.id}" w={c.weight} ms={duration_ms:.2f} q={qcount}-->'
                    f"{html}"
                    "<!--djslots:/c-->"
                )

    is_empty = len(rendered_parts) == 0
    if (
        is_empty
        and spec is not None
        and spec.placeholder is not None
        and (_is_overlay_active(request) or spec.placeholder_in_prod)
    ):
        ph_html = _render_data_placeholder(spec, template_kw, ctx, context, name)
        if ph_html:
            rendered_parts.append(f'<!--djslots:c placeholder="1"-->{ph_html}<!--djslots:/c-->')

    script_tag = _maybe_overlay_script(request)
    ids_attr = ",".join(visible_ids)
    mode_val = spec.render_mode.value if spec is not None else RenderMode.ITEM.value
    version_val = spec.version if spec is not None else 1
    if canonical_name is not None:
        effective_stability = Stability.DEPRECATED.value
        replacement_val = canonical_name
    elif spec is not None:
        effective_stability = spec.stability.value
        replacement_val = spec.replacement if spec.stability == Stability.DEPRECATED else ""
    else:
        effective_stability = Stability.STABLE.value
        replacement_val = ""
    replacement_attr = (
        f' replacement="{escape(replacement_val, quote=True)}"' if replacement_val else ""
    )
    start_comment = (
        f'<!--djslots:start name="{escape(name, quote=True)}" visible={visible_count} '
        f"registered={len(contributions)} empty={1 if is_empty else 0} "
        f'mode="{mode_val}" version={version_val} stability="{effective_stability}"'
        f'{replacement_attr} ids="{escape(ids_attr, quote=True)}"-->'
    )
    end_comment = "<!--djslots:end-->"
    return mark_safe(f"{script_tag}{start_comment}{''.join(rendered_parts)}{end_comment}")
