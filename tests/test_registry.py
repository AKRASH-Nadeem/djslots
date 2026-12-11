"""Mandatory tests 4-7: Registry immutability, freeze guard, deterministic ordering, aliases."""

from __future__ import annotations

import pytest
from hypothesis import given
from hypothesis import strategies as st

from djslots import (
    Contribution,
    RegistryFrozenError,
    SlotSpec,
    contribute,
    declare,
)
from djslots.checks import check_djslots
from djslots.testing import build_snapshot, override_snapshot


def test_frozen_snapshot_immutable() -> None:
    snap = build_snapshot(
        slots=[SlotSpec(name="tests.page.main", description="Main", template="tests/contrib.html")],
        contributions=[
            Contribution(
                id="testapp.one",
                slot="tests.page.main",
                template="tests/contrib.html",
            )
        ],
    )
    with pytest.raises(AttributeError):
        snap.by_slot = {}  # type: ignore[misc]
    with pytest.raises(TypeError):
        snap.by_slot[("x", 1)] = ()  # type: ignore[index]
    with pytest.raises(TypeError):
        snap.slots[("x", 1)] = SlotSpec(  # type: ignore[index]
            name="a.b.c", description="x", template="tests/contrib.html"
        )


def test_register_after_freeze_raises() -> None:
    with pytest.raises(RegistryFrozenError):
        declare(
            SlotSpec(
                name="tests.late.slot",
                description="Too late",
                template="tests/contrib.html",
            )
        )
    with pytest.raises(RegistryFrozenError):
        contribute(
            Contribution(
                id="testapp.late",
                slot="tests.page.main",
                template="tests/contrib.html",
            )
        )


@given(
    items=st.lists(
        st.tuples(
            st.integers(min_value=-1000, max_value=1000),
            st.from_regex(r"testapp\.[a-z][a-z0-9_]{1,10}", fullmatch=True),
        ),
        min_size=1,
        max_size=25,
        unique_by=lambda pair: pair[1],
    )
)
def test_ordering_deterministic(items: list[tuple[int, str]]) -> None:
    contribs = [
        Contribution(
            id=cid,
            slot="tests.page.main",
            template="tests/contrib.html",
            weight=weight,
        )
        for weight, cid in items
    ]
    snap1 = build_snapshot(
        slots=[SlotSpec(name="tests.page.main", description="Main", template="tests/contrib.html")],
        contributions=contribs,
    )
    snap2 = build_snapshot(
        slots=[SlotSpec(name="tests.page.main", description="Main", template="tests/contrib.html")],
        contributions=list(reversed(contribs)),
    )
    ids1 = [c.id for c in snap1.by_slot[("tests.page.main", 1)]]
    ids2 = [c.id for c in snap2.by_slot[("tests.page.main", 1)]]
    expected = [cid for _w, cid in sorted(items, key=lambda p: (p[0], p[1]))]
    assert ids1 == expected
    assert ids2 == expected


def test_alias_resolves_and_warns() -> None:
    spec = SlotSpec(
        name="tests.page.main",
        description="Main",
        template="tests/contrib.html",
        aliases=("tests.page.legacy_main",),
    )
    contrib = Contribution(
        id="testapp.via_alias",
        slot="tests.page.legacy_main",
        template="tests/contrib.html",
    )
    snap = build_snapshot(slots=[spec], contributions=[contrib])

    # Both canonical and alias resolve to the exact same tuple
    assert snap.get_contributions("tests.page.main") is snap.get_contributions(
        "tests.page.legacy_main"
    )
    assert snap.get_contributions("tests.page.main") == (contrib,)

    with override_snapshot(snap):
        messages = check_djslots()
    ids = {m.id for m in messages}
    assert "djslots.W020" in ids
