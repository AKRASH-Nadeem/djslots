"""Django template tags for djslots: {% slot %}."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from django import template
from django.template import Context

from djslots import conf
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
    """Render all visible contributions for the given slot."""
    return _active_slot_renderer(context, name, **kwargs)
