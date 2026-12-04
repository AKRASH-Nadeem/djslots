"""Reproduces the §1.1 context-processor experiment comparing Strategies A, B, and C.

Run with:
    .venv/bin/python benchmarks/strategy_comparison.py
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import django
from django.conf import settings
from django.template import Context, Template
from django.template.loader import get_template, render_to_string
from django.test import RequestFactory

_PROC_CALLS = 0


def counting_processor(request):  # type: ignore[no-untyped-def]
    global _PROC_CALLS
    _PROC_CALLS += 1
    return {"proc_var": "ok"}


def main() -> None:
    if not settings.configured:
        settings.configure(
            SECRET_KEY="bench",
            TEMPLATES=[
                {
                    "BACKEND": "django.template.backends.django.DjangoTemplates",
                    "OPTIONS": {
                        "context_processors": [
                            "django.template.context_processors.request",
                            "benchmarks.strategy_comparison.counting_processor",
                        ],
                        "loaders": [
                            (
                                "django.template.loaders.locmem.Loader",
                                {"contrib.html": "[{{ request.path }}|{{ proc_var }}|{{ x }}]"},
                            )
                        ],
                    },
                }
            ],
        )
        django.setup()

    request = RequestFactory().get("/p")
    n_contribs = 50
    n_pages = 300

    # Strategy A: render_to_string(..., request=request) per contribution
    global _PROC_CALLS
    _PROC_CALLS = 0
    t0 = time.perf_counter()
    for _ in range(n_pages):
        counting_processor(request)  # page render
        for i in range(n_contribs):
            render_to_string("contrib.html", {"x": i}, request=request)
    t_a = time.perf_counter() - t0
    calls_a = _PROC_CALLS

    # Strategy B: get_template().template.render(context) inside context.push()
    _PROC_CALLS = 0
    t0 = time.perf_counter()
    for _ in range(n_pages):
        ctx = Context({"request": request, **counting_processor(request)})
        tpl = get_template("contrib.html").template
        for i in range(n_contribs):
            with ctx.push({"x": i}):
                tpl.render(ctx)
    t_b = time.perf_counter() - t0
    calls_b = _PROC_CALLS

    # Strategy C: template.render(context.new({...})) — broken! Drops request & proc_var
    _PROC_CALLS = 0
    ctx_c = Context({"request": request, **counting_processor(request)})
    tpl_c = get_template("contrib.html").template
    sample_c = tpl_c.render(ctx_c.new({"x": 0}))

    print(f"Strategy A (render_to_string): {t_a:.3f}s, processor calls={calls_a}")
    print(f"Strategy B (context.push):     {t_b:.3f}s, processor calls={calls_b}")
    print(f"Strategy C (context.new):      output={sample_c!r} (drops request & proc_var!)")
    _ = Template


if __name__ == "__main__":
    main()
