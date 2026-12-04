"""Autodiscovered UI contributions for testapp."""

from __future__ import annotations

from djslots import TemplateContribution, contribute

contribute(
    TemplateContribution(
        id="testapp.hello",
        slot="tests.page.main",
        template="tests/contrib.html",
        context_fn=lambda ctx: {"extra_var": "from_testapp"},
    )
)
