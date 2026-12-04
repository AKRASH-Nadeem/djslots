"""Management command: check_slots."""

from __future__ import annotations

from typing import Any

from django.core.management import call_command
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Run only the djslots system checks (fast CI step)."

    def handle(self, *args: Any, **options: Any) -> None:
        call_command("check", "--tag", "djslots", stdout=self.stdout, stderr=self.stderr)
