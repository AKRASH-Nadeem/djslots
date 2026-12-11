# Version specifiers & operators

`djslots.versioning` implements zero-dependency, exact integer-domain contract versioning over positive integers ($\mathbb{Z}^+ = \{1, 2, 3, \dots\}$).

## Slot version (`SlotSpec.version`)

- Type: `int` (default `1`).
- `bool`, `float`, `0`, negative integers, and strings are rejected with `ValueError`.

## Contribution specifiers (`Contribution.version`)

- `None` (default): binds to the slot's default version (highest `Stability.STABLE` version, or highest declared version if none are stable).
- Positive `int` (e.g. `2`): exact match (`== 2`) against declared `SlotSpec.version`s.
- `str`: one or more comma-separated clauses matching `^(==|!=|>=|<=|>|<|=)?\s*([1-9]\d*)$`, evaluated against every declared version of the target slot in `RegistryBuilder.freeze()`.

| Operator | Example | Meaning |
|---|---|---|
| *(bare int)* | `"2"` | `slot_version == 2` |
| `=` / `==` | `"=2"`, `"==2"` | `slot_version == 2` |
| `!=` | `"!=2"` | `slot_version != 2` |
| `>` | `">1"` | `slot_version >= 2` |
| `>=` | `">=2"` | `slot_version >= 2` |
| `<` | `"<4"` | `slot_version <= 3` |
| `<=` | `"<=3"` | `slot_version <= 3` |
| *(compound)* | `">=1, <4, !=2"` | `slot_version in {1, 3}` |

## Canonical grammar & satisfiability rules

`parse_version_specifier()` validates every specifier eagerly in `Contribution.__post_init__` and raises `ValueError` (or `TypeError`) for any ambiguous, redundant, or unsatisfiable constraint:

1. **Positive integer tokens only:** Rejects `bool`, `float`, `0`, negative numbers, leading zeros (`"01"`), dotted strings (`"1.2"`), empty strings/clauses, and unknown operators (`"~=1"`).
2. **Exact-match exclusivity:** `"="` / `"=="` / bare integers cannot be combined with any other clause (rejects `"=1, =2"`, `"=2, >=1"`, `"=2, !=2"`).
3. **Single-bound uniqueness:** At most one lower bound (`>` / `>=`) and at most one upper bound (`<` / `<=`) may appear (rejects `">1, >=2"`, `"<4, <=3"`).
4. **Unique, in-range `!=` exclusions:** Duplicate exclusions (`"!=2, !=2"`) and exclusions outside the effective `[min_v, max_v]` interval (`">=2, !=1"`, `"<3, !=5"`) are rejected.
5. **Non-empty integer solution set:** Empty intervals (`"<1"`, `">1, <2"`, `">3, <2"`) and ranges whose every integer is excluded (`"<=1, !=1"`, `">=2, <=3, !=2, !=3"`) are rejected.
