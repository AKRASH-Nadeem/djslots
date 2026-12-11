"""Unambiguous integer contract versioning and operator specifier algebra."""

from __future__ import annotations

import functools
import re
from dataclasses import dataclass

_INT_TOKEN_RE = re.compile(r"^[1-9]\d*$")
_CLAUSE_RE = re.compile(r"^(==|!=|>=|<=|>|<|=)?\s*([1-9]\d*)$")


def validate_slot_version(value: int) -> int:
    """Validate that a slot contract version is a positive integer (>= 1)."""
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError(
            f"SlotSpec.version must be a positive integer (>= 1), got {value!r}."
        )
    return value


@dataclass(frozen=True, slots=True)
class ParsedVersionSpec:
    """Canonical integer-domain representation of a Contribution.version specifier."""

    min_v: int
    max_v: int | None
    excluded: frozenset[int]

    def matches(self, slot_version: int) -> bool:
        """Return True iff slot_version satisfies the interval and exclusions."""
        if slot_version < self.min_v:
            return False
        if self.max_v is not None and slot_version > self.max_v:
            return False
        return slot_version not in self.excluded


@functools.lru_cache(maxsize=512)
def parse_version_specifier(spec: int | str) -> ParsedVersionSpec:
    """Parse and prove satisfiability of a Contribution.version specifier.

    Supports:
    - Positive int (exact match): 1, 2
    - String exact match: "1", "=1", "==2"
    - Range operators: ">1", ">=1", "<4", "<=3", "!=2"
    - Compound comma-separated ranges: ">=1, <4, !=2"

    Rejects contradictions, empty integer intervals (e.g. ">1, <2", "<1"),
    duplicate/out-of-range exclusions, and redundant bounds (e.g. ">1, >=2").
    """
    if isinstance(spec, bool):
        raise ValueError(f"Contribution.version cannot be a bool, got {spec!r}.")
    if isinstance(spec, int):
        validate_slot_version(spec)
        return ParsedVersionSpec(min_v=spec, max_v=spec, excluded=frozenset())
    if not isinstance(spec, str):
        raise TypeError(
            f"Contribution.version must be an int, str, or None, got {type(spec).__name__}."
        )

    raw = spec.strip()
    if not raw:
        raise ValueError("Contribution.version string cannot be empty.")

    clauses = [part.strip() for part in raw.split(",")]
    if any(not part for part in clauses):
        raise ValueError(f"Contribution.version {spec!r} contains an empty clause.")

    exact_val: int | None = None
    lower_bound: tuple[str, int] | None = None
    upper_bound: tuple[str, int] | None = None
    excluded_list: list[int] = []

    for clause in clauses:
        match = _CLAUSE_RE.match(clause)
        if not match:
            raise ValueError(
                f"Invalid version clause {clause!r} in {spec!r}. "
                "Expected optional operator (=, ==, !=, >, >=, <, <=) and positive integer."
            )
        op = match.group(1) or "=="
        num = int(match.group(2))

        if op in ("=", "=="):
            if exact_val is not None or len(clauses) > 1:
                raise ValueError(
                    f"Exact version clause {clause!r} in {spec!r} cannot be combined "
                    "with other clauses."
                )
            exact_val = num
        elif op in (">", ">="):
            if lower_bound is not None:
                raise ValueError(
                    f"Redundant lower bound {clause!r} in {spec!r}; "
                    "specify at most one '>' or '>=' bound."
                )
            lower_bound = (op, num)
        elif op in ("<", "<="):
            if upper_bound is not None:
                raise ValueError(
                    f"Redundant upper bound {clause!r} in {spec!r}; "
                    "specify at most one '<' or '<=' bound."
                )
            upper_bound = (op, num)
        elif op == "!=":
            if num in excluded_list:
                raise ValueError(f"Duplicate exclusion {clause!r} in {spec!r}.")
            excluded_list.append(num)

    if exact_val is not None:
        return ParsedVersionSpec(min_v=exact_val, max_v=exact_val, excluded=frozenset())

    min_v = 1
    if lower_bound is not None:
        l_op, l_num = lower_bound
        min_v = l_num + 1 if l_op == ">" else l_num

    max_v: int | None = None
    if upper_bound is not None:
        u_op, u_num = upper_bound
        max_v = u_num - 1 if u_op == "<" else u_num

    if max_v is not None and min_v > max_v:
        raise ValueError(
            f"Unsatisfiable version constraint {spec!r}: no positive integer satisfies it."
        )

    for ex in excluded_list:
        if ex < min_v or (max_v is not None and ex > max_v):
            raise ValueError(
                f"Out-of-range exclusion '!=' {ex} in {spec!r}: "
                f"effective range is [{min_v}, {max_v if max_v is not None else 'inf'}]."
            )

    excluded = frozenset(excluded_list)
    if max_v is not None and len(excluded) >= (max_v - min_v + 1):
        raise ValueError(
            f"Unsatisfiable version constraint {spec!r}: all integers in range are excluded."
        )

    return ParsedVersionSpec(min_v=min_v, max_v=max_v, excluded=excluded)


def version_matches(slot_version: int, specifier: int | str | None) -> bool:
    """Return True if specifier is None or matches slot_version."""
    if specifier is None:
        return True
    return parse_version_specifier(specifier).matches(slot_version)
