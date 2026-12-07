# djslots

**WordPress-like UI extensibility slots for Django applications.**

`djslots` lets a host Django application declare named UI extension points (*slots*) in its templates while allowing independent Django apps added to `INSTALLED_APPS` to contribute navigation items, action buttons, and template/callable panels — with zero host template edits.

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

![ISP CRM Demo with djslots DEBUG overlay](assets/demo-overlay.png)

- [Quickstart](quickstart.md) — Declare a slot and contribute a panel in 5 minutes.
- [Concepts & Lifecycle](concepts.md) — Understand autodiscovery, freezing, and context resolution.
- [Security](security.md) — Review the trust model before accepting third-party plugins.
