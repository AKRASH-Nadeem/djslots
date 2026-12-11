"""ORM models for crm_core."""

from __future__ import annotations

from typing import ClassVar

from django.db import models


class Customer(models.Model):
    """ISP subscriber account."""

    name = models.CharField(max_length=120)
    plan = models.CharField(max_length=80)
    status = models.CharField(max_length=30, default="Active")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering: ClassVar[list[str]] = ["id"]

    def __str__(self) -> str:
        return self.name


class EquipmentNote(models.Model):
    """Secondary model used to demonstrate MODEL_MISMATCH visibility gating."""

    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name="equipment_notes")
    note = models.CharField(max_length=200)

    def __str__(self) -> str:
        return f"{self.customer.name}: {self.note}"
