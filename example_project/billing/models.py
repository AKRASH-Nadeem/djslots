"""ORM models for billing."""

from __future__ import annotations

from typing import ClassVar

from django.db import models


class Invoice(models.Model):
    """Customer billing invoice."""

    customer = models.ForeignKey(
        "crm_core.Customer",
        on_delete=models.CASCADE,
        related_name="invoices",
    )
    number = models.CharField(max_length=40, unique=True)
    amount_cents = models.PositiveIntegerField()
    is_paid = models.BooleanField(default=False)
    due_date = models.DateField()

    class Meta:
        ordering: ClassVar[list[str]] = ["-due_date", "id"]

    def __str__(self) -> str:
        return f"{self.number} (${self.amount_cents / 100:.2f})"
