"""djslots: WordPress-like UI extensibility slots for Django."""

from __future__ import annotations

from djslots.conf import API_VERSION
from djslots.contributions import (
    Action,
    CallableContribution,
    MenuGroup,
    MenuItem,
    SlotContext,
    TemplateContribution,
    VisibilityContext,
)
from djslots.declarations import SlotSpec, Stability
from djslots.registry import RegistryFrozenError, contribute, declare

__all__ = [
    "API_VERSION",
    "Action",
    "CallableContribution",
    "MenuGroup",
    "MenuItem",
    "RegistryFrozenError",
    "SlotContext",
    "SlotSpec",
    "Stability",
    "TemplateContribution",
    "VisibilityContext",
    "contribute",
    "declare",
]
