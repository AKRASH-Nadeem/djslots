"""Django signals emitted by djslots."""

from __future__ import annotations

from django.dispatch import Signal

# Sent when a contribution raises an exception in non-STRICT mode.
# kwargs: contribution, slot, exc, request
contribution_failed = Signal()
