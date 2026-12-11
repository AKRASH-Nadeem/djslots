# System checks (`E001`–`W070`)

All checks are registered under the `"djslots"` check tag (`python manage.py check --tag djslots` or `python manage.py check_slots`).

| ID | Level | Trigger condition | Actionable hint |
|---|---|---|---|
| `djslots.E001` | `Error` | Contribution targets an undeclared slot name. | Fuzzy-matches declared slot names (`difflib.get_close_matches`) and suggests typos. |
| `djslots.E002` | `Error` | Duplicate `Contribution.id` registered. | — |
| `djslots.E003` | `Error` | `SlotSpec.template` or `Contribution.template` raises `TemplateDoesNotExist`. | — |
| `djslots.E005` | `Error` | Template policy or `RenderMode` contract violation on any matched `(name, version)`: custom `Contribution.template` when `allow_custom_template=False`, or missing `context_fn` in `LIST`/`AGGREGATE` mode. | Explains whether to remove `template`, set `allow_custom_template=True`, or add `context_fn` for that version. |
| `djslots.E006` | `Error` | Permission string does not match `<app_label>.<codename>`. | — |
| `djslots.E007` | `Error` | `Contribution.id` prefix does not match an installed app label in `INSTALLED_APPS`. | — |
| `djslots.E008` | `Error` | Duplicate `(SlotSpec.name, SlotSpec.version)` with differing spec, or alias/name collision across different canonical slots. | Identifies the conflicting slot and colliding alias. |
| `djslots.E009` | `Error` | `SlotSpec.template` or `Contribution.template` uses `#partial` on Django `< 6.0`. | — |
| `djslots.E010` | `Error` | `django.template.context_processors.request` is missing from `DjangoTemplates` `OPTIONS['context_processors']`. | Points to `settings.py` `TEMPLATES` configuration. |
| `djslots.E011` | `Error` | `Contribution.version` constraint matches **zero** declared versions of the target slot. | Lists the slot's available declared versions (e.g., `v1, v2`). |
| `djslots.W020` | `Warning` | Contribution targets a slot alias, or all matched versions have `Stability.DEPRECATED`. | Displays `deprecated_in` and exact `replacement` (or canonical `spec.name`). |
| `djslots.W030` | `Warning` | Contribution matches a `Stability.EXPERIMENTAL` slot version without `allow_experimental=True`. | Suggests setting `allow_experimental=True` to acknowledge unstable contract. |
| `djslots.W040` | `Warning` | Registered contributions on a `(slot_name, version)` exceed its `SlotSpec.max_contributions`. | — |
| `djslots.W060` | `Warning` | Declared slot has no literal `{% slot "<name>" %}` match in scanned `.html` directories (advisory). | — |
| `djslots.W070` | `Warning` | `Contribution.feature` is set while `DJSLOTS["FEATURE_CHECKER"]` is `None`. | — |
