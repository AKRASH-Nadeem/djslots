# djslots

**WordPress-like UI extensibility slots for Django applications.**

`djslots` lets a host Django application declare named UI extension points (*slots*) in its templates while allowing independent Django apps in `INSTALLED_APPS` to contribute panels, KPI cards, navigation items, and action toolbars—with **zero host template edits** and **zero database tables**.

## Installation

=== "pip"

    ```bash
    pip install djslots
    ```

=== "uv"

    ```bash
    uv add djslots
    ```

- **Supported Python:** `3.12`, `3.13`, `3.14`
- **Supported Django:** `5.2`, `6.0`, `6.1`

![ISP CRM Demo with djslots DEBUG overlay](assets/demo-overlay.png)

## Navigating the documentation

`djslots` documentation follows the **Diátaxis** framework, organized by your goal:

<div class="grid cards" markdown>

-   **Tutorials** — *Learning-oriented*

    ---

    Build your first host slot and plugin contribution step by step.

    [Start the tutorial →](tutorials/index.md)

-   **How-To Guides** — *Work-oriented*

    ---

    Solve real-world tasks: render modes, batching, validators, versioning, and integrations.

    [Browse how-to guides →](how-to/index.md)

-   **Reference** — *Information-oriented*

    ---

    Exact specifications for `SlotSpec`, `Contribution`, operators, checks, and CLI commands.

    [Explore the API reference →](reference/index.md)

-   **Explanation** — *Understanding-oriented*

    ---

    Architecture, Strategy B rendering, security model, comparisons, and FAQs.

    [Read the explanations →](explanation/index.md)

</div>
