"""Django template tags for djslots slot rendering and item resolution."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from django import template
from django.template import Context

from djslots import conf
from djslots.contributions import SlotContext
from djslots.data import ResolvedDataItem, build_slot_data
from djslots.menus import ResolvedItem, build_slot_items, build_slot_menu
from djslots.render import render_slot_debug, render_slot_prod

register = template.Library()

_active_slot_renderer: Callable[..., str] = (
    render_slot_debug if conf.DEBUG_OVERLAY else render_slot_prod
)


def rebind_slot_tag() -> None:
    """Bind the slot tag to the debug or production implementation once at ready()."""
    global _active_slot_renderer
    _active_slot_renderer = render_slot_debug if conf.DEBUG_OVERLAY else render_slot_prod


@register.simple_tag(takes_context=True)
def slot(context: Context, name: str, **kwargs: Any) -> str:
    """Render all visible template/callable contributions for the given slot."""
    return _active_slot_renderer(context, name, **kwargs)


@register.simple_tag(takes_context=True)
def slot_items(context: Context, name: str, **kwargs: Any) -> list[ResolvedItem]:
    """Return visible MenuItem/Action contributions as ResolvedItem objects."""
    request = context["request"]
    ctx = SlotContext(request=request, kwargs=kwargs, template_context=context)
    return build_slot_items(name, ctx)


@register.simple_tag(takes_context=True)
def slot_menu(context: Context, name: str, **kwargs: Any) -> list[ResolvedItem]:
    """Return a resolved menu tree with groups merged and empty groups pruned."""
    request = context["request"]
    ctx = SlotContext(request=request, kwargs=kwargs, template_context=context)
    return build_slot_menu(name, ctx)


@register.simple_tag(takes_context=True)
def slot_data(context: Context, name: str, **kwargs: Any) -> list[ResolvedDataItem]:
    """Return host-typed data from visible providers for the host template to render."""
    request = context["request"]
    ctx = SlotContext(request=request, kwargs=kwargs, template_context=context)
    return build_slot_data(name, ctx)
