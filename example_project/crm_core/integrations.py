"""Third-party integrations for djslots in example_project:
- Feature-flag router (waffle, django-flags, constance, OpenFeature, circuit breaker)
- Permission checker (delegating to user.has_perm for django-rules & django-guardian)
- django-rules predicates
- django-guardian ObjectPermissionChecker per-request helper
- Deterministic A/B experiment bucketing with exposure tracking
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from typing import Any

import rules
from constance import config as constance_config
from django.core.cache import cache
from django.dispatch import receiver
from django.http import HttpRequest
from flags.state import flag_enabled
from guardian.core import ObjectPermissionChecker
from openfeature import api as openfeature_api
from openfeature.evaluation_context import EvaluationContext
from openfeature.flag_evaluation import FlagResolutionDetails, Reason
from openfeature.provider.in_memory_provider import InMemoryFlag, InMemoryProvider
from waffle import flag_is_active, sample_is_active, switch_is_active

from djslots.contributions import SlotContext
from djslots.signals import contribution_failed


# ---------------------------------------------------------------------------
# OpenFeature In-Memory Provider (self-contained, no external sidecar needed)
# ---------------------------------------------------------------------------
def _eval_beta_ai_summary(
    flag: InMemoryFlag[bool], evaluation_context: EvaluationContext
) -> FlagResolutionDetails[bool]:
    enabled = evaluation_context.attributes.get("persona") in {"superuser", "billing"}
    variant = "on" if enabled else "off"
    return FlagResolutionDetails(
        value=flag.variants[variant],
        reason=Reason.TARGETING_MATCH,
        variant=variant,
        flag_metadata=flag.flag_metadata,
    )


_OF_FLAGS = {
    "live-telemetry-badge": InMemoryFlag(
        default_variant="on",
        variants={"on": True, "off": False},
    ),
    "beta-ai-summary": InMemoryFlag(
        default_variant="off",
        variants={"on": True, "off": False},
        context_evaluator=_eval_beta_ai_summary,
    ),
}
openfeature_api.set_provider(InMemoryProvider(_OF_FLAGS))
_of_client = openfeature_api.get_client()


def _of_eval_ctx(request: HttpRequest) -> EvaluationContext:
    user = getattr(request, "user", None)
    key = str(user.pk) if user and user.is_authenticated else "anon"
    return EvaluationContext(
        targeting_key=key,
        attributes={
            "persona": getattr(request, "demo_persona", "superuser"),
            "staff": bool(user and getattr(user, "is_staff", False)),
        },
    )


# ---------------------------------------------------------------------------
# Circuit breaker driven by djslots.signals.contribution_failed
# ---------------------------------------------------------------------------
@receiver(contribution_failed)
def _track_contribution_failure(
    sender: Any,
    contribution: Any,
    slot: str,
    exc: Exception,
    request: HttpRequest,
    **kwargs: Any,
) -> None:
    fail_key = f"djslots:fail:{contribution.id}"
    cache.add(fail_key, 0, timeout=300)
    try:
        count = cache.incr(fail_key)
    except ValueError:
        cache.set(fail_key, 1, timeout=300)
        count = 1
    if count >= 3:
        cache.set(f"djslots:tripped:{contribution.id}", True, timeout=300)


def is_circuit_tripped(contribution_id: str) -> bool:
    return bool(cache.get(f"djslots:tripped:{contribution_id}"))


# ---------------------------------------------------------------------------
# Prefix-routing FEATURE_CHECKER
# ---------------------------------------------------------------------------
def _eval_single_feature(term: str, ctx: SlotContext) -> bool:
    negate = term.startswith("!")
    clean = term.lstrip("!")
    backend, _, name = clean.partition(":")
    req = ctx.request

    if not name:
        # Backward-compatible bare flag name for existing sla_monitoring demo
        if clean == "sla_monitoring":
            session = getattr(req, "session", None)
            val = bool(session.get("sla_feature", True)) if session is not None else True
        else:
            val = flag_is_active(req, clean)
    else:
        match backend:
            case "waffle":
                val = flag_is_active(req, name)
            case "switch":
                val = switch_is_active(name)
            case "sample":
                val = sample_is_active(name)
            case "flags":
                val = flag_enabled(name, request=req)
            case "constance":
                val = bool(getattr(constance_config, name, False))
            case "of":
                val = _of_client.get_boolean_value(name, False, _of_eval_ctx(req))
            case "breaker":
                val = not is_circuit_tripped(name)
            case _:
                val = False  # Fail closed on unknown backend

    return (not val) if negate else val


def is_feature_enabled(feature: str, ctx: SlotContext, contribution: Any = None) -> bool:
    """Route Contribution.feature strings to waffle, flags, constance, OpenFeature, or breaker."""
    if "|" in feature:
        res = any(_eval_single_feature(t.strip(), ctx) for t in feature.split("|"))
    else:
        res = all(_eval_single_feature(t.strip(), ctx) for t in feature.split("&"))
    cid = getattr(contribution, "id", "?")
    print(
        f"[djslots-debug] FEATURE_CHECKER slot={ctx.slot_name} "
        f"contrib={cid} feature={feature!r} -> {res}"
    )
    return res


# ---------------------------------------------------------------------------
# PERMISSION_CHECKER (ensures django-rules & custom backends are consulted)
# ---------------------------------------------------------------------------
def has_permission(user: Any, perm: str, ctx: SlotContext) -> bool:
    """Delegate to user.has_perm so all AUTHENTICATION_BACKENDS (incl. rules) run."""
    if user is None or not getattr(user, "is_active", False):
        print(
            f"[djslots-debug] PERMISSION_CHECKER slot={ctx.slot_name} "
            f"perm={perm!r} -> False (inactive/none)"
        )
        return False
    allowed = bool(user.has_perm(perm))
    print(
        f"[djslots-debug] PERMISSION_CHECKER slot={ctx.slot_name} "
        f"user={user.username} perm={perm!r} -> {allowed}"
    )
    return allowed


# ---------------------------------------------------------------------------
# django-rules predicates
# ---------------------------------------------------------------------------
@rules.predicate
def is_v3_previewer(user: Any, obj: Any = None) -> bool:
    if user is None or not getattr(user, "is_authenticated", False):
        return False
    return bool(user.username == "demo_billing")


@rules.predicate
def can_escalate_customer(user: Any, customer: Any = None) -> bool:
    if user is None or not getattr(user, "is_authenticated", False):
        return False
    if user.is_superuser:
        return True
    if customer is None:
        return user.username == "demo_support"
    return getattr(customer, "status", "") == "Past Due" and user.username == "demo_support"


def register_rules() -> None:
    """Idempotently register django-rules permissions."""
    if not rules.perm_exists("crm_core.preview_v3_ui"):
        rules.add_perm("crm_core.preview_v3_ui", is_v3_previewer)
    if not rules.perm_exists("crm_core.escalate_customer"):
        rules.add_perm("crm_core.escalate_customer", can_escalate_customer)


# ---------------------------------------------------------------------------
# django-guardian per-request ObjectPermissionChecker helper
# ---------------------------------------------------------------------------
def get_guardian_checker(request: HttpRequest) -> ObjectPermissionChecker:
    checker: ObjectPermissionChecker | None = getattr(request, "_guardian_checker", None)
    if checker is None:
        checker = ObjectPermissionChecker(request.user)
        request._guardian_checker = checker  # type: ignore[attr-defined]
    return checker


def obj_perm(perm: str) -> Callable[[SlotContext], bool]:
    """Return a Contribution.visible predicate checking prefetched guardian object perms."""

    def _check(ctx: SlotContext) -> bool:
        obj = ctx.get("object")
        if obj is None:
            return False
        user = getattr(ctx.request, "user", None)
        if user is None or getattr(user, "is_anonymous", True):
            return False
        return bool(get_guardian_checker(ctx.request).has_perm(perm, obj))

    return _check


# ---------------------------------------------------------------------------
# A/B Testing with sticky bucketing and exposure logging (Stage 4: visible=)
# ---------------------------------------------------------------------------
def get_ab_variant(ctx: SlotContext, experiment: str) -> str:
    """Assign sticky A/B variant and record exposure only in visible=/context_fn."""
    request = ctx.request
    cache_dict: dict[str, str] = request.__dict__.setdefault("_ab_variants", {})
    if experiment in cache_dict:
        return cache_dict[experiment]

    session = getattr(request, "session", None)
    override = request.GET.get(f"ab_{experiment}")
    if override in ("control", "test"):
        variant = override
        if session is not None:
            session[f"ab_{experiment}"] = variant
    elif session is not None and session.get(f"ab_{experiment}") in ("control", "test"):
        variant = str(session[f"ab_{experiment}"])
    else:
        user = getattr(request, "user", None)
        uid = str(user.pk) if user and getattr(user, "is_authenticated", False) else "anon"
        digest = hashlib.sha256(f"{experiment}:{uid}".encode()).digest()[0]
        variant = "test" if (digest % 2 == 1) else "control"

    cache_dict[experiment] = variant

    # Record exposure in session so tests & inspector UI can verify who was exposed
    if session is not None:
        exposures: list[dict[str, str]] = list(session.get("ab_exposures", []))
        entry = {
            "experiment": experiment,
            "variant": variant,
            "persona": getattr(request, "demo_persona", "superuser"),
        }
        if entry not in exposures:
            exposures.append(entry)
            session["ab_exposures"] = exposures[-20:]

    return variant


def in_variant(experiment: str, *names: str) -> Callable[[SlotContext], bool]:
    """Predicate for Contribution.visible so exposure only fires after permissions pass."""
    return lambda ctx: get_ab_variant(ctx, experiment) in names
