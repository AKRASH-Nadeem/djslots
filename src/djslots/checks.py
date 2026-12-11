"""Django system checks for djslots (E001-E003, E005-E011, W020, W030, W040, W060, W070)."""

from __future__ import annotations

import re
from collections.abc import Sequence
from difflib import get_close_matches
from pathlib import Path
from typing import Any

import django
from django.apps import apps
from django.conf import settings
from django.core.checks import CheckMessage, Error, Warning, register
from django.template import TemplateDoesNotExist
from django.template.loader import get_template

from djslots import conf, registry
from djslots.contributions import Contribution
from djslots.declarations import RenderMode, Stability
from djslots.versioning import version_matches

_PERM_RE = re.compile(r"^[a-zA-Z0-9_]+\.[a-zA-Z0-9_]+$")
_TAG_USAGE_RE = re.compile(r"\{%\s*slot\s+[\"']([^\"']+)[\"']")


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


def _check_template_ref(
    template_name: str,
    *,
    owner_label: str,
    obj: Any,
) -> list[CheckMessage]:
    """Validate partial syntax (Django >= 6.0) and template existence (E009 / E003)."""
    if "#" in template_name and django.VERSION < (6, 0):
        return [
            Error(
                f"{owner_label} template {template_name!r} contains '#': "
                "partial addressing requires Django >= 6.0.",
                id="djslots.E009",
                obj=obj,
            )
        ]
    try:
        get_template(template_name)
    except TemplateDoesNotExist:
        return [
            Error(
                f"{owner_label} template {template_name!r} not found.",
                id="djslots.E003",
                obj=obj,
            )
        ]
    return []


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

    # E009 & E003: contribution template checks (when specified)
    if c.template:
        messages.extend(
            _check_template_ref(c.template, owner_label=f"Contribution {c.id!r}", obj=c)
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

    spec = snap.slots.get(c.slot)
    if spec is not None:
        # E011: per-slot contract version mismatch
        if c.version is not None and not version_matches(spec.version, c.version):
            messages.append(
                Error(
                    f"Contribution {c.id!r} version constraint {c.version!r} does not match "
                    f"slot {spec.name!r} version {spec.version}.",
                    hint=(
                        f"Update contribution {c.id!r} (and its 'version' constraint) "
                        f"to support slot {spec.name!r} version {spec.version}."
                    ),
                    id="djslots.E011",
                    obj=c,
                )
            )

        # E005: template policy & render_mode contract checks
        if c.template and not spec.allow_custom_template:
            hint = (
                f"Remove 'template' from contribution {c.id!r} to use slot {spec.name!r}'s "
                f"host template {spec.template!r}."
                if spec.render_mode == RenderMode.AGGREGATE
                else (
                    f"Remove 'template' from contribution {c.id!r} to use slot "
                    f"{spec.name!r}'s host template {spec.template!r}, or set "
                    "allow_custom_template=True on the slot."
                )
            )
            messages.append(
                Error(
                    f"Contribution {c.id!r} specifies custom template {c.template!r}, "
                    f"which is disallowed by slot {spec.name!r}.",
                    hint=hint,
                    id="djslots.E005",
                    obj=c,
                )
            )

        if spec.render_mode in (RenderMode.LIST, RenderMode.AGGREGATE) and c.context_fn is None:
            expected_ret = (
                "list[dict]" if spec.render_mode == RenderMode.LIST else "dict or list[dict]"
            )
            messages.append(
                Error(
                    f"Contribution {c.id!r} in {spec.render_mode.value} slot {spec.name!r} "
                    "requires 'context_fn'.",
                    hint=(
                        f"Provide a 'context_fn' returning {expected_ret} for "
                        f"{spec.render_mode.value} slot {spec.name!r}."
                    ),
                    id="djslots.E005",
                    obj=c,
                )
            )

        # W020: deprecated alias or DEPRECATED slot
        if c.slot in snap.alias_to_canonical:
            messages.append(
                Warning(
                    f"Contribution {c.id!r} targets deprecated alias {c.slot!r}; "
                    f"use {spec.name!r} instead.",
                    hint=f"Update contribution {c.id!r} to target slot={spec.name!r}.",
                    id="djslots.W020",
                    obj=c,
                )
            )
        elif spec.stability == Stability.DEPRECATED:
            dep_in = f" (deprecated in {spec.deprecated_in})" if spec.deprecated_in else ""
            repl = f"; use {spec.replacement!r} instead." if spec.replacement else "."
            messages.append(
                Warning(
                    f"Contribution {c.id!r} targets deprecated slot {spec.name!r}{dep_in}{repl}",
                    hint=(
                        f"Migrate contribution {c.id!r} to {spec.replacement!r}."
                        if spec.replacement
                        else None
                    ),
                    id="djslots.W020",
                    obj=c,
                )
            )

        # W030: unacknowledged experimental slot
        if spec.stability == Stability.EXPERIMENTAL and not c.allow_experimental:
            messages.append(
                Warning(
                    f"Contribution {c.id!r} targets experimental slot {spec.name!r}; "
                    "pass allow_experimental=True to acknowledge unstable contract.",
                    hint=(
                        f"Set allow_experimental=True on contribution {c.id!r} to acknowledge "
                        f"that slot {spec.name!r} may change without deprecation."
                    ),
                    id="djslots.W030",
                    obj=c,
                )
            )

    return messages


@register("djslots")
def check_djslots(app_configs: Sequence[Any] | None = None, **kwargs: Any) -> list[CheckMessage]:
    """Core djslots system checks (E001-E003, E005-E011, W020, W030, W040, W060, W070)."""
    messages: list[CheckMessage] = []
    snap = registry._snapshot
    installed_labels = _installed_app_labels()

    # E010: request context processor
    if not _has_request_context_processor():
        messages.append(
            Error(
                "'django.template.context_processors.request' must be enabled in "
                "DjangoTemplates OPTIONS['context_processors'].",
                hint=(
                    "In settings.py, add 'django.template.context_processors.request' "
                    "to TEMPLATES for the DjangoTemplates backend under "
                    "OPTIONS['context_processors']."
                ),
                id="djslots.E010",
            )
        )

    # E008: duplicate slot declarations & alias collisions
    for _existing, dup in snap.duplicate_slots:
        messages.append(
            Error(
                f"Duplicate slot declaration for {dup.name!r} with differing spec.",
                hint=f"Ensure {dup.name!r} is declared only once across slots.py modules.",
                id="djslots.E008",
                obj=dup,
            )
        )

    for colliding_name, existing_spec, colliding_spec in snap.alias_collisions:
        messages.append(
            Error(
                f"Slot alias or name {colliding_name!r} on {colliding_spec.name!r} collides "
                f"with slot {existing_spec.name!r}.",
                hint=(
                    f"Rename or remove colliding alias {colliding_name!r} on slot "
                    f"{colliding_spec.name!r} (already claimed by {existing_spec.name!r})."
                ),
                id="djslots.E008",
                obj=colliding_spec,
            )
        )

    # E001: undeclared slot targets
    for c in snap.undeclared_contributions:
        matches = get_close_matches(c.slot, snap.canonical_slots, n=1, cutoff=0.7)
        messages.append(
            Error(
                f"Contribution {c.id!r} targets undeclared slot {c.slot!r}.",
                hint=f"Did you mean the declared slot {matches[0]!r}?" if matches else None,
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

    # Per-slot template checks (E003 / E009)
    for spec in snap.canonical_slots.values():
        messages.extend(
            _check_template_ref(spec.template, owner_label=f"Slot {spec.name!r}", obj=spec)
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
            names_to_check = {slot_name, *spec.aliases}
            if not (names_to_check & used_names):
                messages.append(
                    Warning(
                        f"Slot {slot_name!r} is declared but no literal template tag usage "
                        "was found in scanned templates (advisory).",
                        id="djslots.W060",
                        obj=spec,
                    )
                )

    return messages
