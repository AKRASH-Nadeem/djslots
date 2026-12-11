"""Demo persona and feature-flag middleware for the ISP CRM example project."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from django.contrib.auth.models import AnonymousUser, User
from django.http import HttpRequest, HttpResponse

from crm_core.demo_data import ensure_demo_data

PERSONA_USERNAMES = {
    "superuser": "demo_superuser",
    "billing": "demo_billing",
    "support": "demo_support",
    "viewer": "demo_viewer",
}


def is_feature_enabled(feature: str, ctx: Any) -> bool:
    """Feature checker hook reading the session-toggled SLA feature flag."""
    if feature == "sla_monitoring":
        session = getattr(ctx.request, "session", None)
        if session is not None:
            return bool(session.get("sla_feature", True))
    return True


class DemoPersonaMiddleware:
    """Switch active demo user (?persona=...) and feature flag (?sla_feature=1|0)."""

    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        ensure_demo_data()

        persona = request.GET.get("persona")
        if persona in (*PERSONA_USERNAMES, "anonymous"):
            request.session["demo_persona"] = persona

        sla_param = request.GET.get("sla_feature")
        if sla_param in ("0", "1"):
            request.session["sla_feature"] = sla_param == "1"

        active_persona = request.session.get("demo_persona", "superuser")
        if active_persona == "anonymous":
            request.user = AnonymousUser()
        else:
            username = PERSONA_USERNAMES.get(active_persona, "demo_superuser")
            user = User.objects.filter(username=username).first()
            if user is not None:
                # Touch permissions once so _perm_cache demonstrates O(1) lookup where populated
                user.get_all_permissions()
                request.user = user

        request.demo_persona = active_persona  # type: ignore[attr-defined]
        request.sla_feature = bool(request.session.get("sla_feature", True))  # type: ignore[attr-defined]
        return self.get_response(request)
