"""ORM models for tickets."""

from __future__ import annotations

from typing import ClassVar

from django.db import models


class SupportTicket(models.Model):
    """Customer support ticket."""

    customer = models.ForeignKey(
        "crm_core.Customer",
        on_delete=models.CASCADE,
        related_name="tickets",
    )
    subject = models.CharField(max_length=160)
    priority = models.CharField(max_length=20, default="Normal")
    is_open = models.BooleanField(default=True)
    sla_breached = models.BooleanField(default=False)

    class Meta:
        ordering: ClassVar[list[str]] = ["-sla_breached", "-id"]

    def __str__(self) -> str:
        return self.subject
