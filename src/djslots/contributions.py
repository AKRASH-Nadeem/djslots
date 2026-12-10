"""Contribution types and context objects for djslots."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from typing import Any, Literal
from urllib.parse import urlsplit

import django
from django.http import HttpRequest
from django.template import Context
from django.utils.functional import Promise
from django.utils.safestring import SafeString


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


def _validate_href(href: str) -> None:
    if not href:
        return
    if not is_safe_action_href(href):
        raise ValueError(f"Action.href must start with '/', 'http://', or 'https://'; got {href!r}")


def is_safe_action_href(href: str) -> bool:
    """Return whether an Action href is a safe relative or explicit HTTP(S) URL."""
    if not href or href != href.strip() or "\\" in href:
        return False
    if any(ord(char) < 32 or ord(char) == 127 for char in href):
        return False
    parsed = urlsplit(href)
    if href.startswith("/"):
        return not href.startswith("//") and not parsed.scheme and not parsed.netloc
    return parsed.scheme.lower() in {"http", "https"} and bool(parsed.hostname and parsed.netloc)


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
    visible: Callable[[SlotContext], bool] | None = None
    models: tuple[str, ...] = ()
    active_url_names: tuple[str, ...] = ()
    active_prefixes: tuple[str, ...] = ()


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
    visible: Callable[[SlotContext], bool] | None = None
    models: tuple[str, ...] = ()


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
    visible: Callable[[SlotContext], bool] | None = None
    models: tuple[str, ...] = ()

    def __post_init__(self) -> None:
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
    visible: Callable[[SlotContext], bool] | None = None
    models: tuple[str, ...] = ()

    def __post_init__(self) -> None:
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
    visible: Callable[[SlotContext], bool] | None = None
    models: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True, kw_only=True)
class DataItem:
    """One host-rendered value returned by a data provider."""

    key: str
    value: Any
    weight: int = 100

    def __post_init__(self) -> None:
        if not isinstance(self.key, str) or not self.key or self.key.strip() != self.key:
            raise ValueError("DataItem.key must be non-empty and have no surrounding whitespace.")


@dataclass(frozen=True, slots=True, kw_only=True)
class DataProviderContribution:
    """Contributes zero or more typed values that the host template renders."""

    id: str
    slot: str
    provide: Callable[[SlotContext], Iterable[DataItem]]
    weight: int = 100
    feature: str = ""
    permissions: tuple[str, ...] = ()
    visible: Callable[[SlotContext], bool] | None = None
    models: tuple[str, ...] = ()


Contribution = (
    MenuItem
    | MenuGroup
    | Action
    | TemplateContribution
    | CallableContribution
    | DataProviderContribution
)

ALL_KINDS: frozenset[type] = frozenset(
    {
        MenuItem,
        MenuGroup,
        Action,
        TemplateContribution,
        CallableContribution,
    }
)
DATA_KINDS: frozenset[type] = frozenset({MenuItem, MenuGroup, Action})
RENDER_KINDS: frozenset[type] = frozenset({TemplateContribution, CallableContribution})
