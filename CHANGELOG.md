# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.4.0] - 2026-12-12

### Added
- Built-in default `PERMISSION_CHECKER` auto-detects `AUTHENTICATION_BACKENDS` at boot (`USE_PERM_CACHE_FAST_PATH`), keeping O(1) `_perm_cache` for `ModelBackend`-only projects while delegating to `user.has_perm(perm)` when `django-rules`, `django-guardian`, or custom backends are configured.
- Built-in auto-detecting `FEATURE_CHECKER` for `django-waffle`, `django-flags`, `django-constance`, and `openfeature-sdk` when `DJSLOTS["FEATURE_CHECKER"]` is `None`.
- `SlotContext.slot_name` and `SlotContext.spec` attributes, plus optional 3rd `contribution` parameter on `FEATURE_CHECKER(feature, ctx, contribution)`.
- `example_project/requirements.txt` and live HTMX, Alpine.js, Waffle, Flags, Constance, OpenFeature, Rules, Guardian, Django `ModelForm`/`FormSet`/`form.media`, `messages`, `Paginator`, and `humanize` integration demos (verified across Django 5.2, 6.0, and 6.1).
- New how-to guide `docs/how-to/django-forms-and-ui-utilities.md` plus expanded HTMX, Alpine.js, A/B testing, and contract canary documentation.

### Changed
- Reordered visibility evaluation to `models` → `permissions` → `feature` → `visible` so unauthorized users do not trigger remote flag SDKs or A/B exposure events.
- Keyed `perm_memo` and `feature_memo` on `(key, type(obj), pk_or_id)` when `object` is present in `SlotContext.kwargs`.
- Simplified `visibility.py`, `render.py`, `views.py`, `registry.py`, and partial validation helpers.

### Fixed
- Fixed `overlay.js` top-clipped label clamping, right-edge `pillOnly` clamping, `htmx:afterSettle` discovery, scrollable `<main>` `ResizeObserver`, and keyboard-accessible `.table-scroll` regions in `/__djslots__/`.

## [0.3.0] - 2026-12-12

### Added
- Concurrent multi-version slot support: multiple `SlotSpec` declarations with the same `name` and distinct integer `version` values can coexist in a single `(name, version)` registry (`Snapshot.slots` and `Snapshot.by_slot`).
- `Snapshot.default_versions` resolution (selects the highest `Stability.STABLE` version, or highest declared version if none are stable) and lookup helpers (`resolve_key()`, `get_spec()`, `get_contributions()`, `versions_for()`).
- Call-site version pinning via `{% slot "name" version=... %}` and `render_slot(..., version=...)`, plus `assert_contribution_contract(..., version=...)`.
- Per-version telemetry (`DebugRenderEvent.slot_version`) and separate `(name, version)` cards/entries in `/__djslots__/`, `list_slots`, and `export_slot_catalog`.
- Multi-version `crm.dashboard.subscriber_cards` demo (`v1` deprecated, `v2` stable, `v3` experimental) in `example_project`, plus updated Diátaxis documentation, Mermaid diagrams, FAQs on concurrent versioning & A/B testing separation, and refreshed screenshots (`demo-overlay-versions.png`, `demo-overlay.png`, `demo-inspector.png`, `demo-inspector-telemetry.png`).

### Changed
- Unified `Snapshot.slots` and `Snapshot.by_slot` to use `tuple[str, int]` (`(canonical_name, version)`) keys directly, replacing single-version string keys and `Snapshot.canonical_slots`.
- Updated `djslots.E005`, `E008`, `E011`, `W020`, `W030`, and `W040` system checks to evaluate per matched `(name, version)` and allow shared `SlotSpec.aliases` across versions of the same canonical slot.
- Refactored `assert_contribution_contract()` in `djslots.testing` to share `_validate_item_dict()` and `_check_aggregate_contract()` with `djslots.render`.

### Removed
- Removed the `VisibilityContext` type alias from `djslots` and `djslots.contributions` in favor of `SlotContext`.
- Removed unused `_INT_TOKEN_RE` dead code from `djslots.versioning`.

## [0.2.0] - 2026-12-11

### Added
- Unified `Contribution` model with host-controlled template resolution (`SlotSpec.template`, `SlotSpec.allow_custom_template`, and `{% slot "name" template="..." %}` call-site variant overrides).
- Three explicit slot render modes (`RenderMode.ITEM`, `RenderMode.LIST`, `RenderMode.AGGREGATE`) with `SlotSpec.items_key`, `SlotSpec.max_contributions`, and `SlotSpec.validator` context validation.
- Data-driven `SlotSpec.placeholder` (`dict`, `list[dict]`, or callable) rendered through `SlotSpec.template` (or `{% slot ... template="..." %}`) with `is_placeholder=True` when no visible contributions render.
- Operator-based per-slot contract versioning (`SlotSpec.version` positive integer, `Contribution.version` ranges such as `">=1, <4, !=2"`, `SlotContext.slot_version`, and `djslots.versioning`).
- Lifecycle governance & checks: `Stability.EXPERIMENTAL` opt-in (`allow_experimental`, `djslots.W030`), `Stability.DEPRECATED` migration hints (`djslots.W020`), `SlotSpec.aliases` collision checks (`djslots.E008`), template/mode/version checks (`djslots.E009`-`E011`), and `manage.py check_slots`.
- `example_project` ORM models (`Customer`, `EquipmentNote`, `Invoice`, `SupportTicket`), `DemoPersonaMiddleware`, `FEATURE_CHECKER`, and edge-case scenarios covering `context_fn` queries, `prefetch()`, RBAC/feature gating, batch validation, contract versioning, and `template="..."` overrides.
- Complete Diátaxis MkDocs documentation (`docs/tutorials/`, `docs/how-to/`, `docs/reference/`, `docs/explanation/`) with Mermaid architecture diagrams, code annotations, multi-persona walkthroughs, and refreshed visual assets.

### Changed
- Replaced legacy contribution kind classes (`TemplateContribution`, `LinkContribution`, `ActionContribution`, `BadgeContribution`, `TextContribution`) with the single unified `Contribution` dataclass.
- Updated `SlotSpec.placeholder` from a separate HTML template path to data-driven placeholder context, and removed `placeholder=` from the `{% slot %}` template tag in favor of `template="..."` variant overrides.
- Updated `demo-overlay.gif`, `demo-overlay.png`, `demo-overlay-popover.png`, `demo-customers-list.png`, and `demo-customer-detail.png` to reflect the ORM-backed `example_project` UI.

### Fixed
- Fixed `ITEM`-mode `context_fn` query telemetry (`queries`, `query_ms`, and `sql` capture in `src/djslots/render.py`) and `/__djslots__/` batch row aggregation (`src/djslots/visibility.py`, `src/djslots/views.py`) so contribution-side batch renders do not undercount or omit SQL telemetry.
- Fixed horizontal table overflow in `/__djslots__/` (`src/djslots/templates/djslots/inspector.html`) by wrapping inspector tables in `.table-scroll` (`overflow-x: auto;`) with `white-space: nowrap`.

### Removed
- Removed contribution `kind` / `ContributionKind` subclasses and their kind-specific built-in validators.

## [0.1.0.post2] - 2026-12-08

### Added
- `.github/ISSUE_TEMPLATE/trial-report.yml` issue form for collecting real-world multi-app integration feedback.
- Documentation guides: `docs/migrating-existing-app.md`, `docs/recipes.md`, and `docs/comparison.md` (added to `mkdocs.yml`).
- `.devcontainer/devcontainer.json` for one-click GitHub Codespaces `example_project` demo.
- Animated demo walkthrough (`docs/assets/demo-overlay.gif`) embedded in `README.md`.

### Changed
- Reordered `README.md` with a pain-first hook, Before/After template diff, "Help me test `djslots` before `1.0`" callout, and a 15-minute throwaway-branch trial guide.

## [0.1.0.post1] - 2026-12-07

### Added
- MkDocs documentation site (`mkdocs.yml`, `docs/` guide pages, and `.github/workflows/docs.yml` for GitHub Pages) with Pygments code syntax highlighting (`pymdownx.highlight`, `pymdownx.superfences`, `admonition`).
- Package keywords (`django`, `ui`, `plugins`, `extensibility`, `slots`), `Documentation`, and `Roadmap` URLs in `pyproject.toml`.
- Live ISP CRM demo screenshot (`docs/assets/demo-overlay.png`) showing `?slots=1` overlay.

### Changed
- Rewrote `README.md` as a user-oriented landing page with installation (`pip` / `uv`), `0.1.0` alpha caveats, architecture diagram, alternatives, security trust warning, and demo instructions.
- Updated `CONTRIBUTING.md` to highlight discussion-based feedback on GitHub Discussions.
- Updated GitHub Actions workflow versions (`upload-pages-artifact@v5`, `deploy-pages@v5`, `setup-uv@v10.4.2`).

## [0.1.0] - 2026-12-07

### Added
- Initial release of `djslots`:
  - `SlotSpec` / `declare` and `TemplateContribution`, `CallableContribution`, `MenuGroup`, `MenuItem`, `Action` / `contribute` with immutable `Snapshot` registry.
  - Strategy B rendering (`get_template(...).template.render(context)`), Django 6.0+ `#partial` addressing, and `CallableContribution` support.
  - Pluggable `permissions=`, `feature=`, `models=`, and `visible=` visibility hooks.
  - Slot placeholder UI elements (`SlotSpec.placeholder`, `placeholder_in_prod`) and interactive `?slots=1` / `?slots=0` DEBUG overlay with CSP nonce and HTMX support.
  - Management commands (`check_slots`, `list_slots`, `export_slot_catalog`), `/__djslots__/` inspector, and `example_project` ISP CRM demo.
- GitHub Actions CI (`lint` + Python 3.12–3.14 / Django 5.2–6.1 test matrix), PyPI & TestPyPI Trusted Publishing workflows, and Dependabot.
- Community health files (`CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, `CHANGELOG.md`) and GitHub Issue/PR templates.
