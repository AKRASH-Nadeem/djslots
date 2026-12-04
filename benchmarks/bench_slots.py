"""pytest-benchmark suite for djslots (B1, B2, B5, B6)."""

from __future__ import annotations

from django.template import Context, Template
from django.test import RequestFactory

from djslots import MenuItem, SlotSpec, TemplateContribution
from djslots.testing import build_snapshot, override_snapshot


def test_bench_b1_empty_slot(benchmark) -> None:  # type: ignore[no-untyped-def]
    snap = build_snapshot(slots=[SlotSpec(name="bench.empty.slot", description="Empty")])
    req = RequestFactory().get("/")
    tpl = Template('{% load djslots %}{% slot "bench.empty.slot" %}')
    ctx = Context({"request": req})

    with override_snapshot(snap):
        result = benchmark(tpl.render, ctx)
    assert result == ""


def test_bench_b2_ten_template_contributions(benchmark) -> None:  # type: ignore[no-untyped-def]
    contribs = [
        TemplateContribution(
            id=f"testapp.b{i:02d}",
            slot="bench.ten.slot",
            template="tests/contrib.html",
            weight=i,
        )
        for i in range(10)
    ]
    snap = build_snapshot(
        slots=[SlotSpec(name="bench.ten.slot", description="Ten")],
        contributions=contribs,
    )
    req = RequestFactory().get("/")
    tpl = Template('{% load djslots %}{% slot "bench.ten.slot" %}')
    ctx = Context({"request": req})

    with override_snapshot(snap):
        result = benchmark(tpl.render, ctx)
    assert result.count("contrib") == 10


def test_bench_b5_menu_100_items(benchmark) -> None:  # type: ignore[no-untyped-def]
    contribs = [
        MenuItem(
            id=f"testapp.m{i:03d}",
            slot="bench.menu.slot",
            label=f"Item {i}",
            url_name="home",
            weight=i,
        )
        for i in range(100)
    ]
    snap = build_snapshot(
        slots=[SlotSpec(name="bench.menu.slot", description="Menu")],
        contributions=contribs,
    )
    req = RequestFactory().get("/")
    tpl = Template('{% load djslots %}{% slot_menu "bench.menu.slot" as m %}{{ m|length }}')
    ctx = Context({"request": req})

    with override_snapshot(snap):
        result = benchmark(tpl.render, ctx)
    assert result == "100"


def test_bench_b6_freeze_1000_contributions(benchmark) -> None:  # type: ignore[no-untyped-def]
    slots = [SlotSpec(name="bench.freeze.slot", description="Freeze")]
    contribs = [
        TemplateContribution(
            id=f"testapp.f{i:04d}",
            slot="bench.freeze.slot",
            template="tests/contrib.html",
            weight=1000 - i,
        )
        for i in range(1000)
    ]
    snap = benchmark(build_snapshot, slots, contribs)
    assert len(snap.by_slot["bench.freeze.slot"]) == 1000
