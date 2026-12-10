"""Management command: list_slots [--unused] [--json]."""

from __future__ import annotations

import json
from typing import Any

from django.core.management.base import BaseCommand, CommandParser

from djslots import registry


class Command(BaseCommand):
    help = "List all declared djslots slots and their registered contributions."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument(
            "--unused",
            action="store_true",
            help="Show only declared slots with zero registered contributions.",
        )
        parser.add_argument(
            "--json",
            action="store_true",
            dest="as_json",
            help="Output deterministic JSON.",
        )

    def handle(self, *args: Any, **options: Any) -> None:
        snap = registry._snapshot
        unused_only: bool = bool(options["unused"])
        as_json: bool = bool(options["as_json"])

        records: list[dict[str, Any]] = []
        for slot_name in sorted(snap.canonical_slots):
            spec = snap.canonical_slots[slot_name]
            contribs = snap.by_slot.get(slot_name, ())
            if unused_only and contribs:
                continue
            records.append(
                {
                    "name": spec.name,
                    "description": spec.description,
                    "stability": spec.stability.value,
                    "since": spec.since,
                    "kinds": sorted(k.__name__ for k in spec.kinds),
                    "data_type": spec.data_type.__name__ if spec.data_type else None,
                    "contributions": [
                        {
                            "id": c.id,
                            "kind": type(c).__name__,
                            "weight": c.weight,
                        }
                        for c in contribs
                    ],
                }
            )

        if as_json:
            self.stdout.write(json.dumps(records, indent=2, sort_keys=False))
            return

        if not records:
            self.stdout.write("No matching slots found.")
            return

        for rec in records:
            self.stdout.write(
                f"{rec['name']} [{rec['stability']}] ({len(rec['contributions'])} contributions)"
            )
            for c in rec["contributions"]:
                self.stdout.write(f"  - {c['id']} ({c['kind']}, weight={c['weight']})")
