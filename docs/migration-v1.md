# Versioning & Migration to v1

## Semantic Versioning & `API_VERSION`

`djslots` follows [Semantic Versioning](https://semver.org/):

- **`0.1.x` (Alpha):** Public APIs, `SlotSpec` fields, and contribution dataclasses may change in minor releases while community feedback is incorporated.
- **`1.0.0` and beyond:** Breaking changes to public APIs will follow a formal deprecation cycle before removal.

`djslots.API_VERSION` (currently `1`) allows contributions to declare `requires=API_VERSION` so `check_slots` can flag incompatible plugins.

## Deprecation Policy

- `SlotSpec.stability` (`Stability.EXPERIMENTAL`, `Stability.STABLE`, `Stability.DEPRECATED`) communicates slot lifecycle guarantees to plugin authors.
- Deprecated slots or parameters will emit warnings via `check_slots` and be documented in `CHANGELOG.md` before removal.

## Upgrade Guidance (`0.1.0` → `1.0`)

- Pin `djslots>=0.1,<0.2` in downstream apps during the `0.1.x` alpha series.
- Run `python manage.py check_slots` in CI to catch any newly introduced deprecation warnings or schema mismatches early.
- Follow [GitHub Discussions](https://github.com/AKRASH-Nadeem/djslots/discussions) for the `RFC: slot API and stability` thread.
