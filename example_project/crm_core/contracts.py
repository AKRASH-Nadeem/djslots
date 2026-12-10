"""Host-owned value contracts for app-contributed dashboard cards."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True, slots=True)
class DashboardCard:
    title: str
    value: str
    detail: str
    icon: str
    tone: Literal["blue", "green", "violet", "amber", "red"] = "blue"

    def __post_init__(self) -> None:
        if self.tone not in {"blue", "green", "violet", "amber", "red"}:
            raise ValueError(f"Unsupported dashboard card tone: {self.tone!r}")
