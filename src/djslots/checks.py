"""Django system checks for djslots declarations and contributions."""

from __future__ import annotations

import re
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import django
from django.apps import apps
from django.conf import settings
from django.core.checks import CheckMessage, Error, Tags, Warning, register
from django.template import TemplateDoesNotExist
from django.template.loader import get_template
from django.urls import NoReverseMatch, reverse

from djslots import conf, registry
from djslots.contributions import (
    Action,
    Contribution,
    DataProviderContribution,
    MenuItem,
    TemplateContribution,
    is_safe_action_href,
)

_PERM_RE = re.compile(r"^[a-zA-Z0-9_]+\.[a-zA-Z0-9_]+$")
_TAG_USAGE_RE = re.compile(r"\{%\s*(?:slot|slot_items|slot_menu|slot_data)\s+[\"']([^\"']+)[\"']")


def _installed_app_labels() -> set[str]:
    return {ac.label for ac in apps.get_app_configs()}


def _has_request_context_processor() -> bool:
    for engine in getattr(settings, "TEMPLATES", []):
        if engine.get("BACKEND") == "django.template.backends.django.DjangoTemplates":
            processors = engine.get("OPTIONS", {}).get("context_processors", [])
            if "django.template.context_processors.request" in processors:
                return True
    return False


def _scan_template_slot_usages() -> set[str]:
    """Best-effort static scan of literal slot names in DTL template directories."""
    found: set[str] = set()
    dirs: list[Path] = []

    for engine in getattr(settings, "TEMPLATES", []):
        if engine.get("BACKEND") == "django.template.backends.django.DjangoTemplates":
            for d in engine.get("DIRS", []):
                dirs.append(Path(d))
            if engine.get("APP_DIRS", False):
                for ac in apps.get_app_configs():
                    tpl_dir = Path(ac.path) / "templates"
                    if tpl_dir.is_dir():
                        dirs.append(tpl_dir)

    for base_dir in dirs:
        if not base_dir.is_dir():
            continue
        for path in base_dir.rglob("*.html"):
            try:
                text = path.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            for match in _TAG_USAGE_RE.finditer(text):
                found.add(match.group(1))
    return found


def _check_contribution_fields(
    c: Contribution,
    installed_labels: set[str],
    snap: registry.Snapshot,
) -> list[CheckMessage]:
    messages: list[CheckMessage] = []

    # E007: id prefix must match an installed app label
    if "." not in c.id or c.id.split(".", 1)[0] not in installed_labels:
        messages.append(
            Error(
                f"Contribution {c.id!r} id prefix must match an installed app label.",
                id="djslots.E007",
                obj=c,
            )
        )

    # E006: permissions format app_label.codename
    for perm in c.permissions:
        if not _PERM_RE.match(perm):
            messages.append(
                Error(
                    f"Contribution {c.id!r} has invalid permission {perm!r}; "
                    "expected 'app_label.codename'.",
                    id="djslots.E006",
                    obj=c,
                )
            )

    # E009 & E003: TemplateContribution checks
    if isinstance(c, TemplateContribution):
        if "#" in c.template and django.VERSION < (6, 0):
            messages.append(
                Error(
                    f"Contribution {c.id!r} template {c.template!r} contains '#': "
                    "partial addressing requires Django >= 6.0.",
                    id="djslots.E009",
                    obj=c,
                )
            )
        else:
            try:
                get_template(c.template)
            except TemplateDoesNotExist:
                messages.append(
                    Error(
                        f"Contribution {c.id!r} template {c.template!r} not found.",
                        id="djslots.E003",
                        obj=c,
                    )
                )

    # W070: feature set without FEATURE_CHECKER
    if c.feature and conf.FEATURE_CHECKER is None:
        messages.append(
            Warning(
                f"Contribution {c.id!r} declares feature {c.feature!r}, "
                "but DJSLOTS['FEATURE_CHECKER'] is not configured.",
                id="djslots.W070",
                obj=c,
            )
        )

    # E013: Action.href scheme check
    if isinstance(c, Action) and c.href and not is_safe_action_href(c.href):
        messages.append(
            Error(
                f"Contribution {c.id!r} has unsafe Action.href {c.href!r}.",
                id="djslots.E013",
                obj=c,
            )
        )

    # E005: kind allowed by SlotSpec.kinds
    spec = snap.slots.get(c.slot)
    if spec is not None and type(c) not in spec.kinds:
        messages.append(
            Error(
                f"Contribution {c.id!r} of kind {type(c).__name__} is not allowed "
                f"in slot {spec.name!r}.",
                id="djslots.E005",
                obj=c,
            )
        )
    return messages


@register("djslots")
def check_djslots(app_configs: Sequence[Any] | None = None, **kwargs: Any) -> list[CheckMessage]:
    """Core djslots system checks."""
    messages: list[CheckMessage] = []
    snap = registry._snapshot
    installed_labels = _installed_app_labels()

    # E010: request context processor
    if not _has_request_context_processor():
        messages.append(
            Error(
                "'django.template.context_processors.request' must be enabled in "
                "DjangoTemplates OPTIONS['context_processors'].",
                id="djslots.E010",
            )
        )

    # E008: duplicate slot declarations
    for _existing, dup in snap.duplicate_slots:
        messages.append(
            Error(
                f"Duplicate slot declaration for {dup.name!r} with differing spec.",
                id="djslots.E008",
                obj=dup,
            )
        )

    # E001: undeclared slot targets
    for c in snap.undeclared_contributions:
        messages.append(
            Error(
                f"Contribution {c.id!r} targets undeclared slot {c.slot!r}.",
                id="djslots.E001",
                obj=c,
            )
        )

    # E002: duplicate contribution ids
    for c in snap.duplicate_ids:
        messages.append(
            Error(
                f"Duplicate contribution id {c.id!r}.",
                id="djslots.E002",
                obj=c,
            )
        )

    # Per-contribution checks (all unique contributions)
    for c in snap.by_id.values():
        messages.extend(_check_contribution_fields(c, installed_labels, snap))

    # Per-slot placeholder checks (E003 / E009)
    for spec in snap.canonical_slots.values():
        has_provider_kind = DataProviderContribution in spec.kinds
        if has_provider_kind and spec.data_type is None:
            messages.append(
                Error(
                    f"Slot {spec.name!r} accepts data providers but must declare data_type.",
                    id="djslots.E015",
                    obj=spec,
                )
            )
        if not has_provider_kind and spec.data_type is not None:
            messages.append(
                Error(
                    f"Slot {spec.name!r} declares data_type but does not accept data providers.",
                    id="djslots.E016",
                    obj=spec,
                )
            )
        if isinstance(spec.placeholder, str) and spec.placeholder:
            if "#" in spec.placeholder and django.VERSION < (6, 0):
                messages.append(
                    Error(
                        f"Slot {spec.name!r} placeholder {spec.placeholder!r} contains '#': "
                        "partial addressing requires Django >= 6.0.",
                        id="djslots.E009",
                        obj=spec,
                    )
                )
            else:
                try:
                    get_template(spec.placeholder)
                except TemplateDoesNotExist:
                    messages.append(
                        Error(
                            f"Slot {spec.name!r} placeholder {spec.placeholder!r} not found.",
                            id="djslots.E003",
                            obj=spec,
                        )
                    )

    # W040: max_contributions exceeded
    for slot_name, spec in snap.canonical_slots.items():
        if spec.max_contributions is not None:
            count = len(snap.by_slot.get(slot_name, ()))
            if count > spec.max_contributions:
                messages.append(
                    Warning(
                        f"Slot {slot_name!r} has {count} contributions, exceeding "
                        f"max_contributions={spec.max_contributions}.",
                        id="djslots.W040",
                        obj=spec,
                    )
                )

    # W060: static template scan for unused slots (advisory)
    if snap.canonical_slots:
        used_names = _scan_template_slot_usages()
        for slot_name, spec in snap.canonical_slots.items():
            if slot_name not in used_names:
                messages.append(
                    Warning(
                        f"Slot {slot_name!r} is declared but no literal template tag usage "
                        "was found in scanned templates (advisory).",
                        id="djslots.W060",
                        obj=spec,
                    )
                )

    return messages


@register("djslots", Tags.urls)
def check_djslots_urls(
    app_configs: Sequence[Any] | None = None, **kwargs: Any
) -> list[CheckMessage]:
    """URL reversibility checks for MenuItem and Action contributions (E004, W050)."""
    messages: list[CheckMessage] = []
    snap = registry._snapshot

    for c in snap.by_id.values():
        if not isinstance(c, MenuItem | Action):
            continue
        if not c.url_name:
            continue
        if c.url_args:
            messages.append(
                Warning(
                    f"Contribution {c.id!r} url_name {c.url_name!r} has url_args; "
                    "reversibility is unchecked at startup.",
                    id="djslots.W050",
                    obj=c,
                )
            )
            continue
        try:
            reverse(c.url_name)
        except NoReverseMatch:
            messages.append(
                Error(
                    f"Contribution {c.id!r} url_name {c.url_name!r} could not be reversed.",
                    id="djslots.E004",
                    obj=c,
                )
            )

    return messages
