"""Management command: export_slot_catalog [--format md|json] [--stable-only]."""

from __future__ import annotations

import json
from typing import Any

from django.core.management.base import BaseCommand, CommandParser

from djslots import registry
from djslots.declarations import Stability


class Command(BaseCommand):
    help = "Export a deterministic catalog of declared djslots slots."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument(
            "--format",
            choices=["md", "json"],
            default="md",
            dest="fmt",
            help="Output format (md or json).",
        )
        parser.add_argument(
            "--stable-only",
            action="store_true",
            help="Include only slots with stability == 'stable'.",
        )

    def handle(self, *args: Any, **options: Any) -> None:
        snap = registry._snapshot
        fmt: str = options["fmt"]
        stable_only: bool = bool(options["stable_only"])

        entries: list[dict[str, Any]] = []
        for slot_name in sorted(snap.canonical_slots):
            spec = snap.canonical_slots[slot_name]
            if stable_only and spec.stability != Stability.STABLE:
                continue
            entries.append(
                {
                    "name": spec.name,
                    "description": spec.description,
                    "stability": spec.stability.value,
                    "since": spec.since,
                    "kinds": sorted(k.__name__ for k in spec.kinds),
                    "context": {k: v.__name__ for k, v in sorted(spec.context.items())},
                    "data_type": spec.data_type.__name__ if spec.data_type else None,
                    "max_contributions": spec.max_contributions,
                }
            )

        if fmt == "json":
            self.stdout.write(json.dumps(entries, indent=2))
            return

        lines = ["# Slot Catalog", ""]
        if not entries:
            lines.append("_No slots declared._")
        else:
            lines.append("| Slot | Stability | Since | Kinds | Description |")
            lines.append("|---|---|---|---|---|")
            for e in entries:
                kinds_str = ", ".join(e["kinds"])
                lines.append(
                    f"| `{e['name']}` | {e['stability']} | {e['since']} "
                    f"| {kinds_str} | {e['description']} |"
                )
        self.stdout.write("\n".join(lines))
