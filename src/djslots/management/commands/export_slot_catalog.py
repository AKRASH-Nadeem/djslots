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
                    "context": {k: v.__name__ for k, v in sorted(spec.context.items())},
                    "aliases": list(spec.aliases),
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
            lines.append("| Slot | Version | Mode | Stability | Template | Description |")
            lines.append("|---|---|---|---|---|---|")
            for e in entries:
                tpl_str = f"`{e['template']}`" if e["template"] else "custom"
                lines.append(
                    f"| `{e['name']}` | v{e['version']} | {e['render_mode']} "
                    f"| {e['stability']} | {tpl_str} | {e['description']} |"
                )
        self.stdout.write("\n".join(lines))
