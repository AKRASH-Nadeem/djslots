"""Context processors for dynamic slot contract versions and A/B presentation."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from django.http import HttpRequest
from waffle import flag_is_active


class _LazyVersionMap(dict[str, int | None]):
    """Evaluate version flags/permissions only when a template requests the slot."""

    def __init__(
        self,
        request: HttpRequest,
        rules: dict[str, Callable[[HttpRequest], int | None]],
    ) -> None:
        super().__init__()
        self._request = request
        self._rules = rules

    def __getitem__(self, key: str) -> int | None:
        if key not in self:
            rule = self._rules.get(key)
            super().__setitem__(key, rule(self._request) if rule is not None else None)
        return super().__getitem__(key)


def _subscriber_cards_version(request: HttpRequest) -> int | None:
    if request.GET.get("v3") == "1":
        return 3
    if flag_is_active(request, "kpi_cards_v3"):
        return 3
    user = getattr(request, "user", None)
    if (
        user is not None
        and not getattr(user, "is_superuser", False)
        and user.has_perm("crm_core.preview_v3_ui")
    ):
        return 3
    return None


_VERSION_RULES: dict[str, Callable[[HttpRequest], int | None]] = {
    "subscriber_cards": _subscriber_cards_version,
}


def slot_integrations(request: HttpRequest) -> dict[str, Any]:
    """Expose lazy slot version rules, A/B presentation variants, and exposure log."""
    ab_kpi = request.GET.get("ab_kpi")
    ab_kpi_template = "crm_core/partials/kpi_compact.html" if ab_kpi == "compact" else None
    nav_sort_key = "rank_b" if request.GET.get("nav_sort") == "rank_b" else "rank"
    session = getattr(request, "session", None)
    exposures = session.get("ab_exposures", []) if session is not None else []
    return {
        "slot_versions": _LazyVersionMap(request, _VERSION_RULES),
        "ab_kpi_template": ab_kpi_template,
        "nav_sort_key": nav_sort_key,
        "ab_exposures": exposures,
    }
