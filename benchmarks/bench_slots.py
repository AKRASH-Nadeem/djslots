"""pytest-benchmark suite for djslots (B1, B2, B5, B6)."""

from __future__ import annotations

from django.template import Context, Template
from django.test import RequestFactory

from djslots import Contribution, RenderMode, SlotSpec
from djslots.testing import build_snapshot, override_snapshot


def test_bench_b1_empty_slot(benchmark) -> None:  # type: ignore[no-untyped-def]
    snap = build_snapshot(
        slots=[
            SlotSpec(
                name="bench.empty.slot",
                description="Empty",
                template="tests/contrib.html",
            )
        ]
    )
    req = RequestFactory().get("/")
    tpl = Template('{% load djslots %}{% slot "bench.empty.slot" %}')
    ctx = Context({"request": req})

    with override_snapshot(snap):
        result = benchmark(tpl.render, ctx)
    assert result == ""


def test_bench_b2_ten_template_contributions(benchmark) -> None:  # type: ignore[no-untyped-def]
    contribs = [
        Contribution(
            id=f"testapp.b{i:02d}",
            slot="bench.ten.slot",
            template="tests/contrib.html",
            weight=i,
        )
        for i in range(10)
    ]
    snap = build_snapshot(
        slots=[SlotSpec(name="bench.ten.slot", description="Ten", template="tests/contrib.html")],
        contributions=contribs,
    )
    req = RequestFactory().get("/")
    tpl = Template('{% load djslots %}{% slot "bench.ten.slot" %}')
    ctx = Context({"request": req})

    with override_snapshot(snap):
        result = benchmark(tpl.render, ctx)
    assert result.count("contrib") == 10


def test_bench_b5_aggregate_100_items(benchmark) -> None:  # type: ignore[no-untyped-def]
    contribs = [
        Contribution(
            id=f"testapp.m{i:03d}",
            slot="bench.menu.slot",
            context_fn=lambda _ctx, idx=i: {"id": f"m{idx}", "label": f"Item {idx}"},
            weight=i,
        )
        for i in range(100)
    ]
    snap = build_snapshot(
        slots=[
            SlotSpec(
                name="bench.menu.slot",
                description="Menu",
                template="tests/agg_list.html",
                allow_custom_template=False,
                render_mode=RenderMode.AGGREGATE,
            )
        ],
        contributions=contribs,
    )
    req = RequestFactory().get("/")
    tpl = Template('{% load djslots %}{% slot "bench.menu.slot" %}')
    ctx = Context({"request": req})

    with override_snapshot(snap):
        result = benchmark(tpl.render, ctx)
    assert result.count("<li ") == 100


def test_bench_b6_freeze_1000_contributions(benchmark) -> None:  # type: ignore[no-untyped-def]
    slots = [
        SlotSpec(name="bench.freeze.slot", description="Freeze", template="tests/contrib.html")
    ]
    contribs = [
        Contribution(
            id=f"testapp.f{i:04d}",
            slot="bench.freeze.slot",
            template="tests/contrib.html",
            weight=1000 - i,
        )
        for i in range(1000)
    ]
    snap = benchmark(build_snapshot, slots, contribs)
    assert len(snap.by_slot["bench.freeze.slot"]) == 1000
