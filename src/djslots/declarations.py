"""Slot declarations, render modes, and stability markers for djslots."""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from enum import StrEnum
from types import MappingProxyType
from typing import Any

import django

from djslots.versioning import validate_slot_version

SLOT_NAME_RE = re.compile(r"^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*){2,}$")


def validate_partial_support(template_name: str, owner: str = "Template") -> None:
    """Reject '#' partial addressing on Django < 6.0."""
    if "#" in template_name and django.VERSION < (6, 0):
        raise ValueError(
            f"{owner} {template_name!r} contains '#': partial addressing requires Django >= 6.0."
        )


ContextValidator = Callable[[dict[str, Any]], None] | Callable[[list[dict[str, Any]]], None]
PlaceholderData = (
    dict[str, Any] | list[dict[str, Any]] | Callable[[Any], dict[str, Any] | list[dict[str, Any]]]
)


class Stability(StrEnum):
    """Stability level of a declared slot."""

    STABLE = "stable"
    EXPERIMENTAL = "experimental"
    DEPRECATED = "deprecated"


class RenderMode(StrEnum):
    """Rendering and batching mode enforced by a declared slot."""

    ITEM = "item"
    LIST = "list"
    AGGREGATE = "aggregate"


@dataclass(frozen=True, slots=True, kw_only=True)
class SlotSpec:
    """Contract declared by a host app for an extension point."""

    name: str
    description: str
    template: str
    allow_custom_template: bool = True
    render_mode: RenderMode = RenderMode.ITEM
    items_key: str = "items"
    validator: ContextValidator | None = None
    context: Mapping[str, type] = field(default_factory=lambda: MappingProxyType({}))
    version: int = 1
    stability: Stability = Stability.STABLE
    since: str = ""
    deprecated_in: str = ""
    replacement: str = ""
    aliases: tuple[str, ...] = ()
    max_contributions: int | None = None
    placeholder: PlaceholderData | None = None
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
        if not isinstance(self.template, str) or not self.template.strip():
            raise ValueError(f"SlotSpec {self.name!r} requires a non-empty 'template'.")
        validate_partial_support(self.template, owner=f"SlotSpec {self.name!r} template")
        if not isinstance(self.render_mode, RenderMode):
            raise ValueError(
                f"SlotSpec {self.name!r} render_mode must be a RenderMode enum value, "
                f"got {self.render_mode!r}."
            )
        if not self.items_key.isidentifier() or self.items_key in ("slot_ctx", "is_placeholder"):
            raise ValueError(
                f"SlotSpec {self.name!r} items_key {self.items_key!r} must be a valid "
                "Python identifier and cannot be 'slot_ctx' or 'is_placeholder'."
            )
        if self.render_mode == RenderMode.AGGREGATE and self.allow_custom_template:
            raise ValueError(
                f"SlotSpec {self.name!r} with RenderMode.AGGREGATE requires "
                "allow_custom_template=False."
            )
        if self.validator is not None and not callable(self.validator):
            raise TypeError(
                f"SlotSpec {self.name!r} validator must be callable or None, "
                f"got {type(self.validator).__name__}."
            )
        if self.placeholder is not None and not callable(self.placeholder):
            if self.render_mode in (RenderMode.LIST, RenderMode.AGGREGATE):
                if not isinstance(self.placeholder, list) or not all(
                    isinstance(el, dict) for el in self.placeholder
                ):
                    raise TypeError(
                        f"SlotSpec {self.name!r} placeholder in {self.render_mode.value} mode "
                        "must be list[dict], callable, or None."
                    )
            else:
                is_valid_list = isinstance(self.placeholder, list) and all(
                    isinstance(el, dict) for el in self.placeholder
                )
                if not isinstance(self.placeholder, dict) and not is_valid_list:
                    raise TypeError(
                        f"SlotSpec {self.name!r} placeholder in item mode "
                        "must be dict, list[dict], callable, or None."
                    )
        validate_slot_version(self.version)

        normalized_aliases = tuple(self.aliases)
        seen_aliases: set[str] = set()
        for alias in normalized_aliases:
            if not SLOT_NAME_RE.match(alias):
                raise ValueError(
                    f"Invalid alias {alias!r} on slot {self.name!r}: must match "
                    f"{SLOT_NAME_RE.pattern!r}."
                )
            if alias == self.name:
                raise ValueError(
                    f"SlotSpec {self.name!r} cannot list its own canonical name as an alias."
                )
            if alias in seen_aliases:
                raise ValueError(f"SlotSpec {self.name!r} has duplicate alias {alias!r}.")
            seen_aliases.add(alias)
        object.__setattr__(self, "aliases", normalized_aliases)

        if not isinstance(self.context, MappingProxyType):
            object.__setattr__(self, "context", MappingProxyType(dict(self.context)))
        if not isinstance(self.meta, MappingProxyType):
            object.__setattr__(self, "meta", MappingProxyType(dict(self.meta)))
