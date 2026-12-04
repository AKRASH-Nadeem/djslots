"""noxfile for CI matrix across Python {3.12, 3.13, 3.14} and Django {5.2, 6.0, 6.1}."""

from __future__ import annotations

import nox

PYTHON_VERSIONS = ["3.12", "3.13", "3.14"]
DJANGO_VERSIONS = ["5.2", "6.0", "6.1"]


@nox.session(python=PYTHON_VERSIONS)
@nox.parametrize("django", DJANGO_VERSIONS)
def tests(session: nox.Session, django: str) -> None:
    session.install(f"Django~={django}.0", ".[dev]")
    session.run("pytest", "--cov=djslots", "--cov-fail-under=90")


@nox.session(python="3.13")
def lint(session: nox.Session) -> None:
    session.install(".[dev]")
    session.run("ruff", "check", "src", "tests", "example_project", "benchmarks")
    session.run("mypy", "src")
