# `djslots` implementation plan

**Status:** implementation completed for the current approved scope; provider pilots remain a release decision.
**Based on:** [production and product assessment](assessment.md) and current repository inspection.

## Goal

Make `djslots` a dependable static UI extension-point registry for modular Django applications. A host owns the page structure and publishes stable contracts; installed trusted apps contribute markup or typed data at startup. Keep request rendering predictable, keep CMS/editor concerns out of scope, and make Django partials an optional fragment format rather than a competing extension system.

## Decision: reduce concepts, not type safety

The current five concrete contribution classes mix two distinct jobs:

1. **HTML rendering:** `TemplateContribution` and `CallableContribution` output rendered HTML.
2. **Structured navigation/action data:** `MenuGroup`, `MenuItem`, and `Action` carry routing, ordering, grouping, active-state, and HTTP interaction semantics.

Replacing all five with one `Contribution(data: dict)` would look smaller but would discard type validation, URL reversal, active-route logic, POST/CSRF distinctions, and error checks. It would make every host reimplement those rules and create a weaker public contract.

Recommended end state:

- Keep one explicit **template renderer** contribution. Treat callable HTML as an escape hatch, not the normal path; consider deprecating it in a major API revision if real use is low.
- Add one generic **data provider** contribution. It returns zero or more immutable, typed-by-the-host records, with shared contribution metadata (ID, slot, ordering, visibility). A `SlotSpec` declares the item schema/type and the host renders its own markup.
- Move menu behavior toward a reusable structured-data adapter built on the provider contract. Keep `Action`/menu convenience records as adapters only if pilots show they save meaningful work; they should not define the only kinds of UI a slot accepts.
- Do not use unvalidated dictionaries as the long-term public schema. Accept dataclasses/typed records, validate the returned record type against the slot contract, and keep extensibility in the record type rather than proliferating core classes for cards, badges, tabs, etc.

This resolves the “one app provides many cards with different icon/tone/context” case: one provider can return multiple typed card records, while the host template owns the shared card shell and style tokens. The provider receives the request and slot context plus preloaded view data; it must not silently issue one query per item. Data records carry semantic choices such as `tone="warning"`, not arbitrary CSS.

### Migration policy for contribution types

Do not remove the current menu/action API in the same change as introducing the provider. First implement the provider in parallel and ship adapters/examples. Mark old records as convenience APIs only after the provider has parity for URL resolution, group/active-state behavior, permissions, ordering, confirmation, and POST rendering. Since the package is pre-1.0, a documented breaking release may then remove duplicated implementations. Until parity and adopter feedback exist, retain the current types.

## Work phases

### Phase 1 — correctness and security

- Fix request-local memoization so custom feature/permission hooks that receive `SlotContext` are not memoized across different object/slot contexts. Retain request-level caching only for context-independent Django permission checks, or require an explicit cache-key protocol.
- Tighten `Action.href` validation: reject protocol-relative URLs, control characters, and ambiguous backslash forms; explicitly define whether absolute external HTTP(S) links are allowed. Mirror validation in system checks.
- Use exact canonical slot names; aliases were removed while no external adopters exist.
- Correct the `context_fn` recipe (`SlotContext` has `get()`/`kwargs`, not `extra`); `requires` and API version shims were removed.
- Verify `Action(method="post")` examples use a CSRF-protected form. Keep the UI visibility versus authorization warning adjacent to permission examples.

### Phase 2 — contribution contract and API shape

- Specify a public, immutable data-provider protocol: providers receive `SlotContext`, return zero or more typed `DataItem`s, use unique keys, and have deterministic ordering and isolated/strict errors.
- Require the view/provider boundary to batch ORM work and pass prepared data. Make provider execution once per slot render and materialize results before template iteration.
- Add a `SlotSpec` item type/schema declaration and system checks for incompatible provider types. Avoid requiring a new runtime dependency.
- Add examples for a variable card list with distinct icons and semantic tones, a structured menu, and a host-owned template/partial rendering the records.
- Retain an expected contribution-count warning and instrument HTML/provider duration and query counts in DEBUG. Explain that diagnostics detect expensive work but do not cap or sandbox plugin execution.

### Phase 3 — startup registry and operational behavior

- Validate accepted provider types, ordering, duplicate IDs, and unknown slots before freezing.
- Decide whether request-less rendering is supported. If it is, make request optional through all three template tags and checker defaults. If it is not, document the request context processor as a required integration contract and keep helpers aligned.
- Keep registry discovery and sorting at startup; no database-backed registry, live registration, or per-request app discovery.
- State the trust model accurately: trusted in-process code, exception isolation only, no CPU/memory/database sandbox.

### Phase 4 — docs and API cleanup

- Rewrite the README positioning as “static UI extension points for modular Django apps”; scope “zero host edits” to after a slot contract has been published.
- Add a short decision guide: Django partials/includes for known fragment reuse; components for reusable parameterized widgets; djslots for independent app contributions; CMS placeholders/blocks for editor-authored page content.
- Explain that Django partials render in the current context and `#partial` is a fragment address, not an app-contribution mechanism.
- Document host ownership: allowed data, visual contract, context, ordering, empty state, lifecycle/stability, expected contributor budget, and removal behavior.
- Synchronize supported Python/Django versions, package classifiers, CI matrix, badges, and examples from the versions actually installed in CI.
- Update every code sample and public API reference together; document direct pre-1.0 API changes without a compatibility layer.

### Phase 5 — verification and release gate

1. Run the complete supported Django/Python test matrix, lint, type checks, system checks, example integration tests, and strict docs build.
2. Build both sdist and wheel; install the wheel into a clean example-project environment (do not rely on the source checkout shadowing the installed package).
3. Run migrations, `check`, `check_slots`, and request smoke checks against dashboard, customer detail, customer list, menus/actions, failure isolation, and the debug inspector.
4. Start the example server and inspect the rendered pages in a real browser, including one populated slot, one empty/failing contribution, and `?slots=1`. Confirm console/network behavior and that debug assets are absent when disabled.
5. Benchmark realistic slot sizes and query counts. Publish numbers only with environment, Django version, loader/cache configuration, and baseline methodology.
6. Pilot the provider API in at least three independent multi-app Django projects. Do not make the generic provider or API cleanup a 1.0 commitment until the pilots confirm it solves a repeated need.

## Acceptance criteria

- Two objects in one request can receive different custom checker decisions without cross-object cache leakage.
- Protocol-relative and malformed `Action.href` values fail at construction and system checks; supported relative and explicit HTTP(S) destinations remain clear.
- Slot references resolve only through canonical names; the removed alias API is not part of the contract.
- One provider can return multiple typed card records with distinct icon/tone/context, and the host template controls markup.
- Provider data is obtained once per slot render, is deterministically ordered, and a documented example passes a zero-query budget when data is preloaded.
- Django 6 partial addressing is used only where available, with a separate-template fallback for Django 5.2. The complete matrix remains a CI/release verification task.
- Built artifacts install cleanly into the example project and its pages work through an actual browser smoke test.

## Current execution boundary

The repository has pre-existing local documentation and asset edits. Keep those edits intact while implementing this plan; touch them only where a targeted correction is required by the plan.

### Completed in the approved implementation

- Context-dependent permission/feature checker results are no longer memoized across slot contexts; default Django permission checks retain request-level memoization.
- `Action.href` rejects protocol-relative URLs, backslashes, whitespace padding, and control characters; construction and system checks share the same validator.
- Removed slot aliases, `API_VERSION`/`requires`, reserved `before`/`after`, and the testing-mode helper rather than retaining compatibility wrappers.
- Added opt-in typed providers with host-owned record types, zero/many values, duplicate-key/type enforcement, deterministic ordering, signals, and strict-mode propagation.
- Expanded the example into a host CRM with independent billing, ticket, and monitoring contributions, including variable-length cards, feature-gated empty results, per-row context, and a CSRF-protected POST action.
- Added scenario/reference docs and updated stale template examples to the public resolved-item shape.
- The `context_fn` recipe, contribution-type guide, product positioning, and security language were clarified.
- Regression suite, lint/type checks, strict docs build, wheel install, example checks/tests, and browser smoke checks passed as recorded in the task report.

Menu and action types remain specialized because they encode URL reversal, grouping, active-route, HTTP method, and CSRF-relevant semantics. The generic data provider handles other host-rendered UI values without forcing those contracts into dictionaries. Adoption pilots are still needed before claiming the provider API is proven across projects.

## Research informing the contribution decision

- [Django partials](https://docs.djangoproject.com/en/6.1/ref/templates/language/#template-partials) are named fragments rendered with current context and can be addressed as `template.html#partial`; they do not discover independent app contributions.
- [Django Components slots](https://django-components.github.io/django-components/docs/getting_started/adding_slots/) are caller-filled slots inside reusable components, including scoped slot data; they solve component composition, not automatic contribution aggregation across installed apps.
- [django CMS placeholders](https://user-guide.django-cms.org/en/latest/explanation/placeholders.html) host editor-authored plugin trees in template-defined regions. [Its typed plugins](https://user-guide.django-cms.org/en/latest/explanation/plugins.html) are designed around editable structured content, so that is a different operational model.
- [Wagtail hooks](https://docs.wagtail.org/en/stable/reference/hooks.html) provide targeted contribution points for Wagtail surfaces such as page-listing buttons. Their success supports narrow, host-defined extension contracts rather than one universal UI element schema.
- [Wagtail custom StreamField blocks](https://docs.wagtail.org/en/stable-7.4.x/advanced_topics/customization/streamfield_blocks.html) show the value of typed structured records rendered by the host, but are for editor-managed content and are not a direct dependency/model for `djslots`.
