"""Contribution types and context objects for djslots."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Literal

import django
from django.http import HttpRequest
from django.template import Context
from django.utils.functional import Promise
from django.utils.safestring import SafeString

if TYPE_CHECKING:
    pass


@dataclass(frozen=True, slots=True)
class SlotContext:
    """Runtime context passed to contribution predicates, context_fn, and callables."""

    request: HttpRequest
    kwargs: Mapping[str, Any]
    template_context: Context

    def __getitem__(self, key: str) -> Any:
        if key in self.kwargs:
            return self.kwargs[key]
        return self.template_context[key]

    def get(self, key: str, default: Any = None) -> Any:
        if key in self.kwargs:
            return self.kwargs[key]
        return self.template_context.get(key, default)


VisibilityContext = SlotContext


def _validate_href(href: str) -> None:
    if not href:
        return
    lowered = href.strip().lower()
    if not (
        lowered.startswith("/") or lowered.startswith("http://") or lowered.startswith("https://")
    ):
        raise ValueError(f"Action.href must start with '/', 'http://', or 'https://'; got {href!r}")


def _validate_base_fields(
    before: Any,
    after: Any,
) -> None:
    if before is not None or after is not None:
        raise NotImplementedError(
            "before/after ordering is reserved in djslots V1 and not implemented."
        )


@dataclass(frozen=True, slots=True, kw_only=True)
class MenuItem:
    """Navigation menu item data contribution."""

    id: str
    slot: str
    label: str | Promise
    url_name: str
    url_args: tuple[Any, ...] = ()
    icon: str = ""
    group: str | None = None
    weight: int = 100
    feature: str = ""
    permissions: tuple[str, ...] = ()
    visible: Callable[[VisibilityContext], bool] | None = None
    models: tuple[str, ...] = ()
    active_url_names: tuple[str, ...] = ()
    active_prefixes: tuple[str, ...] = ()
    requires: int | None = None
    before: None = None
    after: None = None

    def __post_init__(self) -> None:
        _validate_base_fields(self.before, self.after)


@dataclass(frozen=True, slots=True, kw_only=True)
class MenuGroup:
    """Navigation menu group data contribution."""

    id: str
    slot: str
    label: str | Promise
    slug: str
    icon: str = ""
    weight: int = 100
    feature: str = ""
    permissions: tuple[str, ...] = ()
    visible: Callable[[VisibilityContext], bool] | None = None
    models: tuple[str, ...] = ()
    requires: int | None = None
    before: None = None
    after: None = None

    def __post_init__(self) -> None:
        _validate_base_fields(self.before, self.after)


@dataclass(frozen=True, slots=True, kw_only=True)
class Action:
    """Button/link action data contribution."""

    id: str
    slot: str
    label: str | Promise
    url_name: str = ""
    url_args: tuple[Any, ...] = ()
    href: str = ""
    method: Literal["get", "post"] = "get"
    icon: str = ""
    confirm: str | Promise | None = None
    weight: int = 100
    feature: str = ""
    permissions: tuple[str, ...] = ()
    visible: Callable[[VisibilityContext], bool] | None = None
    models: tuple[str, ...] = ()
    requires: int | None = None
    before: None = None
    after: None = None

    def __post_init__(self) -> None:
        _validate_base_fields(self.before, self.after)
        if not self.url_name and not self.href:
            raise ValueError("Action requires either 'url_name' or 'href'.")
        if self.href:
            _validate_href(self.href)
        if self.method not in ("get", "post"):
            raise ValueError(f"Action.method must be 'get' or 'post'; got {self.method!r}")


@dataclass(frozen=True, slots=True, kw_only=True)
class TemplateContribution:
    """Template-backed UI contribution rendered with Strategy B."""

    id: str
    slot: str
    template: str
    context_fn: Callable[[SlotContext], dict[str, Any]] | None = None
    weight: int = 100
    feature: str = ""
    permissions: tuple[str, ...] = ()
    visible: Callable[[VisibilityContext], bool] | None = None
    models: tuple[str, ...] = ()
    requires: int | None = None
    before: None = None
    after: None = None

    def __post_init__(self) -> None:
        _validate_base_fields(self.before, self.after)
        if "#" in self.template and django.VERSION < (6, 0):
            raise ValueError(
                f"Template string {self.template!r} contains '#': "
                "partial addressing requires Django >= 6.0."
            )


@dataclass(frozen=True, slots=True, kw_only=True)
class CallableContribution:
    """Callable escape-hatch UI contribution returning SafeString."""

    id: str
    slot: str
    render: Callable[[SlotContext], SafeString]
    weight: int = 100
    feature: str = ""
    permissions: tuple[str, ...] = ()
    visible: Callable[[VisibilityContext], bool] | None = None
    models: tuple[str, ...] = ()
    requires: int | None = None
    before: None = None
    after: None = None

    def __post_init__(self) -> None:
        _validate_base_fields(self.before, self.after)


Contribution = MenuItem | MenuGroup | Action | TemplateContribution | CallableContribution

ALL_KINDS: frozenset[type] = frozenset(
    {MenuItem, MenuGroup, Action, TemplateContribution, CallableContribution}
)
DATA_KINDS: frozenset[type] = frozenset({MenuItem, MenuGroup, Action})
RENDER_KINDS: frozenset[type] = frozenset({TemplateContribution, CallableContribution})
