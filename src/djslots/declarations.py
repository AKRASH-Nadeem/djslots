"""Slot declarations and stability metadata for djslots."""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from enum import StrEnum
from types import MappingProxyType
from typing import Any

import django
from django.utils.safestring import SafeString

from djslots.contributions import ALL_KINDS

SLOT_NAME_RE = re.compile(r"^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*){2,}$")


class Stability(StrEnum):
    """Stability level of a declared slot."""

    STABLE = "stable"
    EXPERIMENTAL = "experimental"


@dataclass(frozen=True, slots=True, kw_only=True)
class SlotSpec:
    """Contract declared by a host app for an extension point."""

    name: str
    description: str
    kinds: frozenset[type] = ALL_KINDS
    context: Mapping[str, type] = field(default_factory=lambda: MappingProxyType({}))
    data_type: type | None = None
    stability: Stability = Stability.STABLE
    since: str = "0.1"
    max_contributions: int | None = None
    placeholder: str | Callable[[Any], SafeString] = ""
    placeholder_in_prod: bool = False
    meta: Mapping[str, Any] = field(default_factory=lambda: MappingProxyType({}))

    def __post_init__(self) -> None:
        if not SLOT_NAME_RE.match(self.name):
            raise ValueError(
                f"Invalid slot name {self.name!r}: must match {SLOT_NAME_RE.pattern!r} "
                "(e.g. 'crm.customer.detail.sidebar')."
            )
        if not self.description.strip():
            raise ValueError(f"SlotSpec {self.name!r} requires a non-empty description.")
        if self.data_type is not None and not isinstance(self.data_type, type):
            raise TypeError("SlotSpec.data_type must be a type or None.")
        if (
            isinstance(self.placeholder, str)
            and "#" in self.placeholder
            and django.VERSION < (6, 0)
        ):
            raise ValueError(
                f"Placeholder template {self.placeholder!r} contains '#': "
                "partial addressing requires Django >= 6.0."
            )
        if not isinstance(self.context, MappingProxyType):
            object.__setattr__(self, "context", MappingProxyType(dict(self.context)))
        if not isinstance(self.kinds, frozenset):
            object.__setattr__(self, "kinds", frozenset(self.kinds))
        if not isinstance(self.meta, MappingProxyType):
            object.__setattr__(self, "meta", MappingProxyType(dict(self.meta)))
