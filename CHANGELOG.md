# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.1.0.post3] - 2026-12-10

### Added
- Typed, host-rendered data providers and a CRM example where multiple apps contribute variable-length dashboard cards.
- Scenario guide, complete example-project walkthrough, and contribution/API references.
- Inspector timing and query metrics for typed data providers.

### Changed
- Removed pre-1.0 compatibility shims and reserved ordering fields; slot names are canonical and numeric weights define order.
- Expanded the example with row-scoped actions, a CSRF-protected POST action, opt-in failure isolation, and HTMX fragment behavior.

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
