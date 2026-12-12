"""Contribution model and runtime context objects for djslots."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from django.http import HttpRequest
from django.template import Context

from djslots.declarations import validate_partial_support
from djslots.versioning import parse_version_specifier

if TYPE_CHECKING:
    from djslots.declarations import SlotSpec


@dataclass(frozen=True, slots=True)
class SlotContext:
    """Runtime context passed to contribution predicates, context_fn, and templates."""

    request: HttpRequest
    kwargs: Mapping[str, Any]
    template_context: Context
    slot_version: int = 1
    is_placeholder: bool = False
    slot_name: str = ""
    spec: SlotSpec | None = None

    def __getitem__(self, key: str) -> Any:
        if key in self.kwargs:
            return self.kwargs[key]
        return self.template_context[key]

    def get(self, key: str, default: Any = None) -> Any:
        if key in self.kwargs:
            return self.kwargs[key]
        return self.template_context.get(key, default)


@dataclass(frozen=True, slots=True, kw_only=True)
class Contribution:
    """Unified template-backed UI contribution."""

    id: str
    slot: str
    template: str = ""
    context_fn: Callable[[SlotContext], dict[str, Any] | list[dict[str, Any]]] | None = None
    version: int | str | None = None
    allow_experimental: bool = False
    weight: int = 100
    feature: str = ""
    permissions: tuple[str, ...] = ()
    visible: Callable[[SlotContext], bool] | None = None
    models: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if self.template:
            validate_partial_support(self.template, owner="Template string")
        if self.version is not None:
            parse_version_specifier(self.version)
