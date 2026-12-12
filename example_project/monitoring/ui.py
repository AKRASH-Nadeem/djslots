"""Monitoring UI contributions (failure isolation & partial batch failure demo)."""

from __future__ import annotations

from django.conf import settings

from djslots import Contribution, SlotContext, contribute

contribute(
    Contribution(
        id="monitoring.uptime_widget",
        slot="crm.dashboard.widgets",
        template="monitoring/uptime_widget.html",
        feature="of:live-telemetry-badge&!constance:DISABLE_MONITORING_UI",
        weight=300,
    )
)
contribute(
    Contribution(
        id="monitoring.openfeature_beta",
        slot="crm.dashboard.widgets",
        template="crm_core/partials/default_widget.html",
        feature="of:beta-ai-summary",
        context_fn=lambda _ctx: {
            "title": "AI Network Summary (OpenFeature)",
            "body": "Enabled for superuser & billing personas via OpenFeature EvaluationContext.",
        },
        weight=305,
    )
)


def _broken_context(_ctx: SlotContext) -> dict[str, object]:
    raise ConnectionError("Simulated telemetry backend timeout")


def _telemetry_batch(_ctx: SlotContext) -> list[dict[str, object]]:
    return [
        {"title": "Core Latency", "value": "1.2ms", "color": "#0284c7"},
        {"title": "Invalid Telemetry Card"},  # Missing 'value' -> isolated by _validate_kpi_card
        {"title": "Packet Loss", "value": "0.01%", "color": "#16a34a"},
    ]


if getattr(settings, "MONITORING_BROKEN_WIDGET", False):
    contribute(
        Contribution(
            id="monitoring.broken_widget",
            slot="crm.dashboard.widgets",
            template="monitoring/uptime_widget.html",
            context_fn=_broken_context,
            weight=310,
        )
    )
    contribute(
        Contribution(
            id="monitoring.telemetry_cards_batch",
            slot="crm.dashboard.subscriber_cards",
            context_fn=_telemetry_batch,
            version=2,
            weight=40,
        )
    )
