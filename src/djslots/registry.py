"""Slot and contribution registry: Builder -> immutable Snapshot."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType

from djslots.contributions import Contribution
from djslots.declarations import SlotSpec


class RegistryFrozenError(RuntimeError):
    """Raised when declare() or contribute() is called after the registry is frozen."""


@dataclass(frozen=True, slots=True)
class Snapshot:
    """Immutable, pre-sorted, thread-safe registry snapshot."""

    slots: Mapping[str, SlotSpec]
    by_slot: Mapping[str, tuple[Contribution, ...]]
    by_id: Mapping[str, Contribution]
    canonical_slots: Mapping[str, SlotSpec] = field(default_factory=lambda: MappingProxyType({}))
    undeclared_contributions: tuple[Contribution, ...] = ()
    duplicate_ids: tuple[Contribution, ...] = ()
    duplicate_slots: tuple[tuple[SlotSpec, SlotSpec], ...] = ()
    alias_collisions: tuple[tuple[str, SlotSpec, SlotSpec], ...] = ()
    alias_to_canonical: Mapping[str, str] = field(default_factory=lambda: MappingProxyType({}))


EMPTY_SNAPSHOT = Snapshot(
    slots=MappingProxyType({}),
    by_slot=MappingProxyType({}),
    by_id=MappingProxyType({}),
    canonical_slots=MappingProxyType({}),
    undeclared_contributions=(),
    duplicate_ids=(),
    duplicate_slots=(),
    alias_collisions=(),
    alias_to_canonical=MappingProxyType({}),
)


class RegistryBuilder:
    """Mutable builder used exclusively during the discovery phase."""

    def __init__(self) -> None:
        self._slots: list[SlotSpec] = []
        self._contributions: list[Contribution] = []
        self._closed: bool = False

    @property
    def closed(self) -> bool:
        return self._closed

    def add_slot(self, spec: SlotSpec) -> None:
        if self._closed:
            raise RegistryFrozenError(
                f"Cannot declare slot {spec.name!r}: djslots registry is frozen."
            )
        self._slots.append(spec)

    def add_contribution(self, contribution: Contribution) -> None:
        if self._closed:
            raise RegistryFrozenError(
                f"Cannot register contribution {contribution.id!r}: djslots registry is frozen."
            )
        self._contributions.append(contribution)

    def freeze(self) -> Snapshot:
        """Build an immutable Snapshot and close this builder."""
        self._closed = True

        canonical_slots: dict[str, SlotSpec] = {}
        slots: dict[str, SlotSpec] = {}
        alias_to_canonical: dict[str, str] = {}
        duplicate_slots: list[tuple[SlotSpec, SlotSpec]] = []
        alias_collisions: list[tuple[str, SlotSpec, SlotSpec]] = []
        owned_aliases: dict[str, list[str]] = {}

        for spec in self._slots:
            if spec.name in canonical_slots:
                existing = canonical_slots[spec.name]
                if existing != spec:
                    duplicate_slots.append((existing, spec))
                continue
            if spec.name in slots:
                alias_collisions.append((spec.name, slots[spec.name], spec))
                continue
            canonical_slots[spec.name] = spec
            slots[spec.name] = spec
            spec_aliases: list[str] = []
            for alias in spec.aliases:
                if alias in slots:
                    alias_collisions.append((alias, slots[alias], spec))
                    continue
                slots[alias] = spec
                alias_to_canonical[alias] = spec.name
                spec_aliases.append(alias)
            owned_aliases[spec.name] = spec_aliases

        by_id: dict[str, Contribution] = {}
        duplicate_ids: list[Contribution] = []
        undeclared_contributions: list[Contribution] = []
        grouped: dict[str, list[Contribution]] = {}

        for c in self._contributions:
            if c.id in by_id:
                duplicate_ids.append(c)
                continue
            by_id[c.id] = c

            target_spec = slots.get(c.slot)
            if target_spec is None:
                undeclared_contributions.append(c)
                continue

            grouped.setdefault(target_spec.name, []).append(c)

        by_slot: dict[str, tuple[Contribution, ...]] = {}
        for canonical_name in canonical_slots:
            items = grouped.get(canonical_name, [])
            sorted_tuple = tuple(sorted(items, key=lambda item: (item.weight, item.id)))
            by_slot[canonical_name] = sorted_tuple
            for alias in owned_aliases.get(canonical_name, ()):
                by_slot[alias] = sorted_tuple

        return Snapshot(
            slots=MappingProxyType(slots),
            by_slot=MappingProxyType(by_slot),
            by_id=MappingProxyType(by_id),
            canonical_slots=MappingProxyType(canonical_slots),
            undeclared_contributions=tuple(undeclared_contributions),
            duplicate_ids=tuple(duplicate_ids),
            duplicate_slots=tuple(duplicate_slots),
            alias_collisions=tuple(alias_collisions),
            alias_to_canonical=MappingProxyType(alias_to_canonical),
        )


_builder: RegistryBuilder | None = None
_snapshot: Snapshot = EMPTY_SNAPSHOT


def begin_discovery() -> RegistryBuilder:
    """Reset the active builder for a discovery pass."""
    global _builder
    _builder = RegistryBuilder()
    return _builder


def finalize_discovery() -> Snapshot:
    """Freeze the active builder into the module-level _snapshot."""
    global _snapshot
    if _builder is None:
        _snapshot = EMPTY_SNAPSHOT
        return _snapshot
    _snapshot = _builder.freeze()
    return _snapshot


def get_snapshot() -> Snapshot:
    """Return the current frozen Snapshot."""
    return _snapshot


def set_snapshot(snapshot: Snapshot) -> Snapshot:
    """Swap the module-level _snapshot (for testing only). Returns previous snapshot."""
    global _snapshot
    previous = _snapshot
    _snapshot = snapshot
    return previous


def declare(spec: SlotSpec) -> None:
    """Declare a slot during the discovery phase (slots.py)."""
    if _builder is None or _builder.closed:
        raise RegistryFrozenError(f"Cannot declare slot {spec.name!r}: djslots registry is frozen.")
    _builder.add_slot(spec)


def contribute(contribution: Contribution) -> None:
    """Register a UI contribution during the discovery phase (ui.py)."""
    if _builder is None or _builder.closed:
        raise RegistryFrozenError(
            f"Cannot register contribution {contribution.id!r}: djslots registry is frozen."
        )
    _builder.add_contribution(contribution)
