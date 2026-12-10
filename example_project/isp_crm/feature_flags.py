"""Request-aware feature policy used by the djslots example project."""

from __future__ import annotations

from djslots import SlotContext


def is_enabled(feature: str, context: SlotContext) -> bool:
    if feature == "ticket_metrics":
        return bool(context.get("show_ticket_metrics", True))
    return False
