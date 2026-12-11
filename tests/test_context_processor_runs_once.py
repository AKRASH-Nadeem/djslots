"""Mandatory tests 1-3: Strategy B context-processor preservation and no-leak guarantee."""

from __future__ import annotations

from django.template import Context, Template
from django.template.loader import get_template
from django.test import RequestFactory, override_settings

from djslots import Contribution, SlotSpec
from djslots.testing import build_snapshot, override_snapshot

_PROCESSOR_CALLS = 0


def counting_processor(request):  # type: ignore[no-untyped-def]
    global _PROCESSOR_CALLS
    _PROCESSOR_CALLS += 1
    return {"proc_marker": f"call-{_PROCESSOR_CALLS}"}


def test_context_processor_runs_once() -> None:
    """50 template contributions on a page must invoke context processors exactly once."""
    global _PROCESSOR_CALLS
    _PROCESSOR_CALLS = 0

    contribs = [
        Contribution(
            id=f"testapp.c{i:02d}",
            slot="tests.page.main",
            template="tests/contrib.html",
            weight=i,
            context_fn=lambda _ctx, idx=i: {"extra_var": f"v{idx}"},  # type: ignore[misc]
        )
        for i in range(50)
    ]
    snap = build_snapshot(
        slots=[SlotSpec(name="tests.page.main", description="Main", template="tests/contrib.html")],
        contributions=contribs,
    )

    templates_setting = [
        {
            "BACKEND": "django.template.backends.django.DjangoTemplates",
            "DIRS": ["tests/templates"],
            "OPTIONS": {
                "context_processors": [
                    "django.template.context_processors.request",
                    "tests.test_context_processor_runs_once.counting_processor",
                ],
                "loaders": [
                    (
                        "django.template.loaders.cached.Loader",
                        [
                            "django.template.loaders.filesystem.Loader",
                            "django.template.loaders.app_directories.Loader",
                        ],
                    )
                ],
            },
        }
    ]

    request = RequestFactory().get("/hello")
    with override_settings(TEMPLATES=templates_setting), override_snapshot(snap):
        from django.shortcuts import render

        # Render via Django's standard render() which runs context processors once for the page
        resp = render(request, "tests/page.html")

    assert resp.status_code == 200
    assert _PROCESSOR_CALLS == 1
    body = resp.content.decode()
    assert body.count('data-req="/hello"') == 50
    assert "v0" in body
    assert "v49" in body


def test_context_new_regression() -> None:
    """Demonstrates why Strategy B (context.push) is required over Strategy C (context.new)."""
    snap = build_snapshot(
        slots=[SlotSpec(name="tests.page.main", description="Main", template="tests/contrib.html")],
        contributions=[
            Contribution(
                id="testapp.req_check",
                slot="tests.page.main",
                template="tests/contrib.html",
            )
        ],
    )
    request = RequestFactory().get("/expected-path")
    with override_snapshot(snap):
        tpl = get_template("tests/page.html")
        rendered = tpl.render({}, request=request)
    assert 'data-req="/expected-path"' in rendered

    # Document Strategy C trap directly: context.new() drops request and processor values
    inner_tpl = get_template("tests/contrib.html").template  # type: ignore[attr-defined]
    parent_ctx = Context({"request": request})
    broken_c = inner_tpl.render(parent_ctx.new({"extra_var": "x"}))
    assert 'data-req=""' in broken_c


def test_push_does_not_leak() -> None:
    """Variables returned by context_fn must not leak into subsequent template nodes."""
    snap = build_snapshot(
        slots=[SlotSpec(name="tests.page.main", description="Main", template="tests/contrib.html")],
        contributions=[
            Contribution(
                id="testapp.leaker",
                slot="tests.page.main",
                template="tests/contrib.html",
                context_fn=lambda ctx: {"leaked_var": "SECRET"},
            )
        ],
    )
    request = RequestFactory().get("/")
    tpl = Template(
        '{% load djslots %}{% slot "tests.page.main" %}|after={{ leaked_var|default:"clean" }}'
    )
    with override_snapshot(snap):
        out = tpl.render(Context({"request": request}))
    assert out.endswith("|after=clean")
