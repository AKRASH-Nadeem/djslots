# djslots

**Static UI extension points for modular Django applications.**

`djslots` lets a host Django application declare named UI extension points (*slots*) in its templates. Installed trusted apps can contribute navigation, actions, complete template panels, or typed values for host-rendered cards and tabs without further host-template edits.

## Installation

```bash
pip install djslots
```

Or with `uv`:

```bash
uv add djslots
```

**Supported versions:** Python `3.12+` and Django `5.2`, `6.0`, `6.1`.

> **0.1.0 Alpha Notice:** `djslots` is currently in `0.1.0` alpha. Slot names and public APIs may evolve before `1.0`. Applications and installed apps control the visibility of contributions.

## Where to Next?

![ISP CRM Demo walkthrough with djslots DEBUG overlay and inspector](assets/demo-overlay.gif)

- [Quickstart](quickstart.md) — Declare a slot and contribute a panel in 5 minutes.
- [Comparison (Django 6.0 Partials & Alternatives)](comparison.md) — Understand when to use `djslots`, Django 6.0 partials, or both together.
- [Recipes](recipes.md) — Copy-pasteable patterns for `#partial` contributions, menus, actions, and `context_fn`.
- [UI extension scenarios](scenarios.md) — Choose the right contribution shape and see supported and out-of-scope cases.
- [Example project](example-project.md) — Run the CRM integration and inspect each scenario.
- [Concepts & Lifecycle](concepts.md) — Understand autodiscovery, freezing, and context resolution.
- [Security](security.md) — Review the trust model before accepting third-party plugins.
- [Production Assessment](assessment.md) — Read the candid product, code, and performance review.
- [Implementation Plan](implementation-plan.md) — See the staged fixes and API direction.
- [Early-stage API policy](migration-v1.md) — Understand direct pre-1.0 API changes.
