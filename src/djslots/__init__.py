"""Static UI extension points for modular Django applications."""

from __future__ import annotations

from djslots.contributions import (
    Action,
    CallableContribution,
    DataItem,
    DataProviderContribution,
    MenuGroup,
    MenuItem,
    SlotContext,
    TemplateContribution,
)
from djslots.data import ResolvedDataItem
from djslots.declarations import SlotSpec, Stability
from djslots.registry import RegistryFrozenError, contribute, declare

__all__ = [
    "Action",
    "CallableContribution",
    "DataItem",
    "DataProviderContribution",
    "MenuGroup",
    "MenuItem",
    "RegistryFrozenError",
    "ResolvedDataItem",
    "SlotContext",
    "SlotSpec",
    "Stability",
    "TemplateContribution",
    "contribute",
    "declare",
]
