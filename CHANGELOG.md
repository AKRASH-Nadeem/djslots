# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.2.0] - 2026-12-11

### Added
- Unified `Contribution` model with host-controlled template resolution (`SlotSpec.template`, `SlotSpec.allow_custom_template`, and `{% slot "name" template="..." %}` call-site variant overrides).
- Three explicit slot render modes (`RenderMode.ITEM`, `RenderMode.LIST`, `RenderMode.AGGREGATE`) with `SlotSpec.items_key`, `SlotSpec.max_items`, and `SlotSpec.validator` context validation.
- Data-driven `SlotSpec.placeholder` (`dict`, `list[dict]`, or callable) rendered through `SlotSpec.template` (or `{% slot ... template="..." %}`) with `is_placeholder=True` when no visible contributions render.
- Operator-based per-slot contract versioning (`SlotSpec.version` positive integer, `Contribution.version` ranges such as `">=1, <4, !=2"`, `SlotContext.slot_version`, and `djslots.versioning`).
- Lifecycle governance & checks: `Stability.EXPERIMENTAL` opt-in (`allow_experimental`, `djslots.W030`), `Stability.DEPRECATED` migration hints (`djslots.W020`), `SlotSpec.aliases` collision checks (`djslots.E008`), template/mode/version checks (`djslots.E009`-`E017`), and `manage.py check_slots`.
- `example_project` ORM models (`Customer`, `Invoice`, `Ticket`, `NodeMetric`), `DemoPersonaMiddleware`, `FEATURE_CHECKER`, and 8 edge-case scenarios covering `context_fn` queries, `prefetch()`, RBAC/feature gating, batch validation, contract versioning, and `template="..."` overrides.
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
