# CLI commands & inspector

## Management commands

### `check_slots`

```bash
python manage.py check_slots
```

Runs `check --tag djslots` for fast CI validation.

### `list_slots`

```bash
python manage.py list_slots [--unused] [--json]
```

- `--unused`: Lists only declared `(slot_name, version)` entries with zero registered contributions.
- `--json`: Outputs deterministic JSON for every declared `(slot_name, version)` including `version`, `render_mode`, `items_key`, `template`, `allow_custom_template`, `has_validator`, `stability`, `since`, `deprecated_in`, `replacement`, `aliases`, and per-contribution `id`, `template`, `version`, `allow_experimental`, `weight`.

### `export_slot_catalog`

```bash
python manage.py export_slot_catalog [--format md|json] [--stable-only]
```

- `--format md|json`: Exports every declared `(slot_name, version)` as a Markdown table or JSON array (default `md`).
- `--stable-only`: Excludes `experimental` and `deprecated` slots.

## Inspector view (`/__djslots__/`)

Include `djslots.urls` in `urls.py`:

```python
from django.urls import include, path

urlpatterns = [
    ...,
    path("__djslots__/", include("djslots.urls")),
]
```

- Returns HTTP `404` when `settings.DEBUG` is `False`.
- Displays declared `(slot_name, version)` cards, contract versions, render modes, lifecycle badges, deprecation metadata, aliases, and per-contribution `Template`, `Version`, `Permissions`, `Last ms` (including `context_fn` + template render), `Queries` (aggregated across batch items via `render_seq` and separated by `slot_version`), and `Status` (`visible`, `hidden (REASON)`, or `error: ...`).

## Query-string & cookie overlay (`?slots=1` / `?slots=0`)

- `?slots=1`: Enables the overlay and sets `djslots_overlay=1` cookie.
- `?slots=0`: Disables the overlay and clears the `djslots_overlay` cookie.
