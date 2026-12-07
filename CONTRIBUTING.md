# Contributing to `djslots`

Thank you for your interest in contributing to `djslots`!

## Getting Started

1. Fork the repository and clone your fork.
2. Set up a virtual environment with `uv` (recommended):

   ```bash
   uv venv --python 3.13
   uv pip install -e ".[dev]"
   ```

## Running Checks Locally

Every pull request must pass tests (with >=90% coverage), `ruff`, and `mypy`:

```bash
.venv/bin/pytest --cov=djslots --cov-fail-under=90
.venv/bin/ruff check src tests example_project benchmarks
.venv/bin/ruff format --check src tests example_project benchmarks
.venv/bin/mypy src
.venv/bin/python example_project/manage.py check_slots
```

To test across the full Python/Django matrix locally, run `nox`.

## Feedback & Discussions

Before opening an issue or pull request for a new feature, API change, or usage question, please use [GitHub Discussions](https://github.com/AKRASH-Nadeem/djslots/discussions):

- **Q&A:** Usage questions and integration help.
- **Ideas & RFCs:** Propose changes to slot APIs, stability guarantees, or new contribution types.
- **Feedback Wanted:** Share what you tried, how long setup took, and any friction you encountered.

## Pull Request Guidelines

- **Discuss big changes first:** Open a [GitHub Discussion](https://github.com/AKRASH-Nadeem/djslots/discussions) or Issue before implementing large API changes.
- **Keep PRs focused:** One feature or bug fix per PR, with tests covering new behavior.
- **Follow code style:** Use `ruff format` and strict type annotations (`mypy --strict` is enabled on `src/`).
- **No CSS / theme lock-in:** Keep `djslots` protocol-only.

## Security Issues

Please **do not** open a public issue for security vulnerabilities. See [SECURITY.md](SECURITY.md) or use [GitHub Private Vulnerability Reporting](https://github.com/AKRASH-Nadeem/djslots/security/advisories/new).
