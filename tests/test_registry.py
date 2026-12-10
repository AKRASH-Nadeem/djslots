"""Registry immutability, freeze guard, and deterministic ordering."""

from __future__ import annotations

import pytest
from hypothesis import given
from hypothesis import strategies as st

from djslots import (
    RegistryFrozenError,
    SlotSpec,
    TemplateContribution,
    contribute,
    declare,
)
from djslots.testing import build_snapshot


def test_frozen_snapshot_immutable() -> None:
    snap = build_snapshot(
        slots=[SlotSpec(name="tests.page.main", description="Main")],
        contributions=[
            TemplateContribution(
                id="testapp.one",
                slot="tests.page.main",
                template="tests/contrib.html",
            )
        ],
    )
    with pytest.raises(AttributeError):
        snap.by_slot = {}  # type: ignore[misc]
    with pytest.raises(TypeError):
        snap.by_slot["x"] = ()  # type: ignore[index]
    with pytest.raises(TypeError):
        snap.slots["x"] = SlotSpec(name="a.b.c", description="x")  # type: ignore[index]


def test_register_after_freeze_raises() -> None:
    with pytest.raises(RegistryFrozenError):
        declare(SlotSpec(name="tests.late.slot", description="Too late"))
    with pytest.raises(RegistryFrozenError):
        contribute(
            TemplateContribution(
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
        TemplateContribution(
            id=cid,
            slot="tests.page.main",
            template="tests/contrib.html",
            weight=weight,
        )
        for weight, cid in items
    ]
    snap1 = build_snapshot(
        slots=[SlotSpec(name="tests.page.main", description="Main")],
        contributions=contribs,
    )
    snap2 = build_snapshot(
        slots=[SlotSpec(name="tests.page.main", description="Main")],
        contributions=list(reversed(contribs)),
    )
    ids1 = [c.id for c in snap1.by_slot["tests.page.main"]]
    ids2 = [c.id for c in snap2.by_slot["tests.page.main"]]
    expected = [cid for _w, cid in sorted(items, key=lambda p: (p[0], p[1]))]
    assert ids1 == expected
    assert ids2 == expected


def test_only_declared_slot_names_receive_contributions() -> None:
    spec = SlotSpec(name="tests.page.main", description="Main")
    contrib = TemplateContribution(
        id="testapp.target_old_name",
        slot="tests.page.legacy_main",
        template="tests/contrib.html",
    )
    snap = build_snapshot(slots=[spec], contributions=[contrib])
    assert "tests.page.main" in snap.slots
    assert "tests.page.legacy_main" not in snap.slots
    assert contrib in snap.undeclared_contributions
