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
                    "version": spec.version,
                    "render_mode": spec.render_mode.value,
                    "items_key": spec.items_key,
                    "template": spec.template,
                    "allow_custom_template": spec.allow_custom_template,
                    "has_validator": spec.validator is not None,
                    "stability": spec.stability.value,
                    "since": spec.since,
                    "deprecated_in": spec.deprecated_in,
                    "replacement": spec.replacement,
                    "aliases": list(spec.aliases),
                    "contributions": [
                        {
                            "id": c.id,
                            "template": c.template,
                            "version": c.version,
                            "allow_experimental": c.allow_experimental,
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
                f"{rec['name']} [v{rec['version']}, {rec['render_mode']}, {rec['stability']}] "
                f"({len(rec['contributions'])} contributions)"
            )
            for c in rec["contributions"]:
                tpl = c["template"] or (rec["template"] or "—")
                ver = f", v={c['version']}" if c["version"] is not None else ""
                self.stdout.write(f"  - {c['id']} (template={tpl}{ver}, weight={c['weight']})")
