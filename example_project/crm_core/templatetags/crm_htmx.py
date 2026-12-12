"""Template filters for safe HTMX attribute serialization."""

from __future__ import annotations

import json
from typing import Any

from django import template

register = template.Library()


@register.filter
def hx_json(value: Any) -> str:
    """Serialize value as compact JSON; leave autoescaping to Django."""
    return json.dumps(value, separators=(",", ":"))
