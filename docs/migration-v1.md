# Early-stage API policy

`djslots` is pre-1.0 software. Public APIs, slot contracts, and contribution types may change directly while the package is being shaped. Breaking changes will be documented in the release notes and updated examples, but the package will not retain compatibility shims or require a deprecation cycle before 1.0.

Deploy the host app and all contributing Django apps together. They are discovered and frozen as one startup registry, so a host slot rename or contribution API change should be updated in the same codebase/release. Run `python manage.py check_slots` as part of deployment validation.

When upgrading, read the release notes, update imports and declarations directly, run the example project and tests, then build and install the package artifact used by the deployment. Do not depend on removed aliases or old slot names.
