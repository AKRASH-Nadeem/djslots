"""Slot and contribution registry: Builder -> immutable Snapshot."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType

from djslots.contributions import Contribution
from djslots.declarations import SlotSpec, Stability
from djslots.versioning import version_matches


class RegistryFrozenError(RuntimeError):
    """Raised when declare() or contribute() is called after the registry is frozen."""


@dataclass(frozen=True, slots=True)
class Snapshot:
    """Immutable, pre-sorted, thread-safe registry snapshot keyed by (name, version)."""

    slots: Mapping[tuple[str, int], SlotSpec]
    by_slot: Mapping[tuple[str, int], tuple[Contribution, ...]]
    default_versions: Mapping[str, int]
    by_id: Mapping[str, Contribution]
    undeclared_contributions: tuple[Contribution, ...] = ()
    duplicate_ids: tuple[Contribution, ...] = ()
    duplicate_slots: tuple[tuple[SlotSpec, SlotSpec], ...] = ()
    alias_collisions: tuple[tuple[str, SlotSpec, SlotSpec], ...] = ()
    alias_to_canonical: Mapping[str, str] = field(default_factory=lambda: MappingProxyType({}))

    def resolve_key(self, name: str, version: int | None = None) -> tuple[str, int] | None:
        """Resolve a slot name or alias + optional version to a (canonical_name, version) key."""
        canonical = self.alias_to_canonical.get(name, name)
        ver = version if version is not None else self.default_versions.get(canonical)
        if ver is None:
            return None
        key = (canonical, ver)
        return key if key in self.slots else None

    def get_spec(self, name: str, version: int | None = None) -> SlotSpec | None:
        """Return the SlotSpec for a slot name/alias and optional version."""
        key = self.resolve_key(name, version=version)
        return self.slots.get(key) if key is not None else None

    def get_contributions(self, name: str, version: int | None = None) -> tuple[Contribution, ...]:
        """Return pre-sorted contributions for a slot name/alias and optional version."""
        key = self.resolve_key(name, version=version)
        return self.by_slot.get(key, ()) if key is not None else ()

    def versions_for(self, name: str) -> tuple[SlotSpec, ...]:
        """Return all declared SlotSpecs for a slot name/alias, sorted by version ascending."""
        canonical = self.alias_to_canonical.get(name, name)
        specs = [spec for (slot_name, _ver), spec in self.slots.items() if slot_name == canonical]
        specs.sort(key=lambda s: s.version)
        return tuple(specs)


EMPTY_SNAPSHOT = Snapshot(
    slots=MappingProxyType({}),
    by_slot=MappingProxyType({}),
    default_versions=MappingProxyType({}),
    by_id=MappingProxyType({}),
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

        slots: dict[tuple[str, int], SlotSpec] = {}
        name_owner: dict[str, str] = {}
        first_spec_for_name: dict[str, SlotSpec] = {}
        alias_to_canonical: dict[str, str] = {}
        duplicate_slots: list[tuple[SlotSpec, SlotSpec]] = []
        alias_collisions: list[tuple[str, SlotSpec, SlotSpec]] = []

        for spec in self._slots:
            key = (spec.name, spec.version)
            if key in slots:
                existing = slots[key]
                if existing != spec:
                    duplicate_slots.append((existing, spec))
                continue

            owner = name_owner.get(spec.name)
            if owner is not None and owner != spec.name:
                alias_collisions.append((spec.name, first_spec_for_name[spec.name], spec))
                continue

            slots[key] = spec
            name_owner.setdefault(spec.name, spec.name)
            first_spec_for_name.setdefault(spec.name, spec)

            for alias in spec.aliases:
                alias_owner = name_owner.get(alias)
                if alias_owner is not None and alias_owner != spec.name:
                    alias_collisions.append((alias, first_spec_for_name[alias], spec))
                    continue
                name_owner[alias] = spec.name
                first_spec_for_name.setdefault(alias, spec)
                alias_to_canonical[alias] = spec.name

        versions_by_name: dict[str, list[SlotSpec]] = {}
        for spec in slots.values():
            versions_by_name.setdefault(spec.name, []).append(spec)

        default_versions: dict[str, int] = {}
        for canonical_name, specs in versions_by_name.items():
            specs.sort(key=lambda s: s.version)
            stable_specs = [s for s in specs if s.stability == Stability.STABLE]
            default_spec = stable_specs[-1] if stable_specs else specs[-1]
            default_versions[canonical_name] = default_spec.version

        by_id: dict[str, Contribution] = {}
        duplicate_ids: list[Contribution] = []
        undeclared_contributions: list[Contribution] = []
        grouped: dict[tuple[str, int], list[Contribution]] = {}

        for c in self._contributions:
            if c.id in by_id:
                duplicate_ids.append(c)
                continue
            by_id[c.id] = c

            canonical = alias_to_canonical.get(c.slot, c.slot)
            if canonical not in default_versions:
                undeclared_contributions.append(c)
                continue

            if c.version is None:
                grouped.setdefault((canonical, default_versions[canonical]), []).append(c)
            else:
                for spec in versions_by_name[canonical]:
                    if version_matches(spec.version, c.version):
                        grouped.setdefault((canonical, spec.version), []).append(c)

        by_slot: dict[tuple[str, int], tuple[Contribution, ...]] = {}
        for key in sorted(slots):
            items = grouped.get(key, [])
            by_slot[key] = tuple(sorted(items, key=lambda item: (item.weight, item.id)))

        return Snapshot(
            slots=MappingProxyType(slots),
            by_slot=MappingProxyType(by_slot),
            default_versions=MappingProxyType(default_versions),
            by_id=MappingProxyType(by_id),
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
