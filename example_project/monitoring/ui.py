"""Monitoring UI contributions (includes optional broken widget for failure isolation demo)."""

from __future__ import annotations

from django.conf import settings

from djslots import TemplateContribution, contribute

contribute(
    TemplateContribution(
        id="monitoring.uptime_widget",
        slot="crm.dashboard.widgets",
        template="monitoring/uptime_widget.html",
        weight=300,
    )
)


def _broken_context(_ctx):  # type: ignore[no-untyped-def]
    raise ConnectionError("Simulated telemetry backend timeout")


if getattr(settings, "MONITORING_BROKEN_WIDGET", False):
    contribute(
        TemplateContribution(
            id="monitoring.broken_widget",
            slot="crm.dashboard.widgets",
            template="monitoring/uptime_widget.html",
            context_fn=_broken_context,
            weight=310,
        )
    )
