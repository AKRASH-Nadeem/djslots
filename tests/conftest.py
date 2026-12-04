"""Pytest configuration for djslots."""

from __future__ import annotations

import pytest

from djslots.testing import enable_testing_mode


@pytest.fixture(autouse=True, scope="session")
def _enable_djslots_testing() -> None:
    enable_testing_mode()
