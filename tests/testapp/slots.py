"""Autodiscovered slot declarations for testapp."""

from __future__ import annotations

from djslots import SlotSpec, declare

declare(
    SlotSpec(
        name="tests.page.main",
        description="Main test page slot.",
        template="tests/contrib.html",
    )
)
