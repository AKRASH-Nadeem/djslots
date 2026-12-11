"""djslots: WordPress-like UI extensibility slots for Django."""

from __future__ import annotations

from djslots.contributions import (
    Contribution,
    SlotContext,
    VisibilityContext,
)
from djslots.declarations import RenderMode, SlotSpec, Stability
from djslots.registry import RegistryFrozenError, contribute, declare

__all__ = [
    "Contribution",
    "RegistryFrozenError",
    "RenderMode",
    "SlotContext",
    "SlotSpec",
    "Stability",
    "VisibilityContext",
    "contribute",
    "declare",
]
