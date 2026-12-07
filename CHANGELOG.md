# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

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
