# Documentation and example-project expansion plan

**Status:** approved and implemented in this change.
**Purpose:** make the documented contract match the code, demonstrate every supported use case in a runnable project, and remove unnecessary early-stage compatibility APIs without carrying migration shims.

## Review summary

The current docs explain the main idea and several APIs, but they do **not yet cover the package’s full supported surface** in a reliable, scenario-led way. The examples are concentrated on template panels, simple navigation, and basic actions. Several examples also disagree with the implementation:

- The `slot_menu` recipe loops through `menu.groups`, but `build_slot_menu()` returns a list of `ResolvedItem` objects; groups are represented by each item’s `children`.
- Recipes use `item.href` for `slot_items`, while `ResolvedItem` exposes `url`.
- The detail-page action example skips object context when it should demonstrate an object-specific extension point; the table example resolves row actions outside the row loop.
- The POST action shape is not shown as a CSRF-protected form.
- Feature-gate setup, object filtering, custom visibility predicates, placeholder behavior, active menu state, contribution failure signaling, and query-budget testing are described sparsely or not shown end to end.
- “Remove an app and its UI cleans itself up” needs to show the startup/restart boundary. The registry is discovered and frozen at startup.

The public pages also mix a conceptual reference, a migration guide, and recipes without a single capability map. The example project demonstrates useful happy paths, but does not currently provide one reproducible example for every documented behavior. The changes below would make it a reference integration project, rather than implying that every possible combination needs its own page.

## Supported scenario inventory

The target docs and example project should cover these **distinct behaviors**, with combinations where useful. This is the bounded meaning of “full coverage”; enumerating every permutation of features would make the guide noisy.

| Scenario | Current API | Planned example and proof |
| --- | --- | --- |
| Host declares a slot; independent installed apps contribute without host imports | `SlotSpec`, `declare`, app `ui.py`, startup discovery | CRM host plus billing/tickets/monitoring; demonstrate add/remove app only after restart |
| Multiple apps fill one slot; stable order and equal-weight tie-break | `weight`; registry sort by `(weight, id)` | Two or more subscriber cards/panels and an explicit ordering example |
| Empty slot and no visible contributions | `{% slot %}` and visibility gates | Empty header-badge slot, plus a hidden-only slot; show empty output and optional placeholder behavior |
| Template contribution and per-contribution context | `TemplateContribution.context_fn`, tag kwargs, `SlotContext` | Billing balance varies by customer; prove pushed context does not leak to the next contribution |
| Django partial contribution | `template.html#partial` on Django 6+ | Contribute separate KPI and row-action partials. Keep this conditional on Django 6+, with separate-file template equivalent for Django 5.2 |
| Multiple statically configured visual contributions with distinct presentation | Multiple `TemplateContribution`s | Cards with different icon/tone values in contribution context; explain that this is fixed-at-startup and not a variable-length provider |
| Variable number of app-provided cards or records | `DataProviderContribution`, `DataItem`, `SlotSpec.data_type`, and `{% slot_data %}` | Multiple apps return typed zero/many card records; the host renders common markup |
| Flat menu items, groups, empty-group pruning, and active route | `MenuItem`, `MenuGroup`, `{% slot_menu %}` | Correct `children`-based rendering, active link styling, group ordering, and a group with no visible children |
| Action links and object-specific action visibility | `Action`, URL reversal, permissions/models/visible | Detail actions with `object=customer`; row-specific action tag inside each row with object passed explicitly |
| GET vs POST action behavior | `Action.method`, `confirm` | GET links use anchors; POST uses a `<form method="post">`, `{% csrf_token %}`, and submit button. State clearly that UI hiding does not secure the endpoint |
| Feature flag gating and custom policy | feature hook, permission hook, `visible` | Fully configured checker functions with request/object examples; show custom hook context-specific behavior and test it |
| Permission and model gates | `permissions`, `models` | Show visible/hidden behavior for authenticated, anonymous, and object-type cases; demonstrate view-level authorization separately |
| Callable HTML escape hatch | `CallableContribution` returning `SafeString` | One minimal example based on `format_html`; mark template contributions as preferred when markup can live in a template |
| Placeholder fallback | string/callable placeholder, debug/prod setting | Empty slot placeholder in DEBUG and production opt-in; safe return type and example behavior |
| Failure isolation and strict mode | `STRICT`, signal, debug error block | Existing intentionally broken monitoring panel plus a strict-mode test proving the exception propagates; label the demo as deliberate failure |
| Template and URL validation; invalid declarations | `check_slots`, system checks | Show missing template, unresolved URL, unknown slot, duplicate ID, invalid kind, and alias conflict diagnostics, with one expected-failure test per check family |
| Slot catalog, listing, inspector, overlay | management commands and DEBUG URLs/query param | One “developer workflow” from `check_slots` to `list_slots`, JSON export, overlay badge, inspector contribution status |
| Read-only/query-budget contract | `assert_no_lazy_queries`, `assert_contribution_contract` | Preload in the view, render with zero queries, demonstrate a failing query budget without putting ORM calls in a template loop |
| Unit tests with isolated registry | `build_snapshot`, `override_snapshot`, `render_slot` | Test a visible contribution, hidden contribution, error boundary, and no global registry leakage |
| HTMX/partial response usage | Django partial address; overlay suppresses on HTMX | Example returns only a named fragment; explain that partials organize templates and do not discover contributors |
| Runtime configuration and supported Django versions | `DJSLOTS`, `pyproject`/CI version matrix | One complete settings reference with defaults, startup-time behavior, supported versions, and version-specific partial support |

## Recommended doc structure

1. **README:** short product definition, supported use case, limits, install/quick links, and a truthful before/after snippet. No “WordPress-like” promise of user-installed/runtime plugins.
2. **Quickstart:** one minimal host slot and one installed-app template contribution; complete runnable commands and expected result.
3. **Use-case guide:** navigation, detail page panels, toolbar and row actions, dashboard cards, and HTMX fragments. Each case says which app owns the template/data and why.
4. **Contribution reference:** one table covering contribution types, inputs, outputs, use, and limits. Explain why HTML renderers and structured navigation/action records have separate semantics.
5. **Visibility and security:** a gate-order diagram/table, checker signatures, object scoping, endpoint authorization, POST/CSRF, trusted-code boundary, and failure isolation boundary.
6. **Performance and testing:** startup snapshot, context processor behavior, query ownership, no N+1 patterns, query budget helper, and benchmark interpretation.
7. **Operations and diagnostics:** system checks, list/export commands, inspector/overlay, strict mode, app removal/restart, and troubleshooting.
8. **Django partials and alternatives:** explain partial reuse vs app discovery; point component reuse to `django-components`/`django-cotton`; point editor-managed content to CMS tools.
9. **API policy:** replace the forward-looking compatibility guide with a clear pre-1.0 policy that permits direct breaking changes and does not promise deprecation shims.

All snippets should be tested or extracted from tested `example_project` code where practical. Avoid hand-maintained snippets that use wrong attribute names. Put longer scenario explanations in docs and keep `example_project` focused on one coherent CRM story with named routes/pages and a visible expected result.

## Example-project expansion

Keep the existing CRM domain and make the following concrete surfaces easy to inspect:

- **Dashboard:** a core metric plus independently contributed KPI cards; explicit distinct tone/icon context; separate platform widgets; document the current fixed contribution model.
- **Customer detail:** object-specific sidebar panels, an empty/fallback badge slot, header actions, a GET action, and a CSRF-protected POST action.
- **Customer list:** row actions evaluated with the current row object, plus inline HTML actions; do not resolve one global action list outside the loop if it needs row context.
- **Navigation:** flat core links and a grouped support section, visible active state, and feature/permission-hidden entries.
- **Diagnostics:** deliberately broken optional widget controlled by a demo setting, and instructions showing strict and non-strict behavior.
- **Optional-app lifecycle:** document removal from `INSTALLED_APPS` followed by restart; automate a subprocess or settings-based integration test so the snapshot is actually rebuilt without that app.
- **HTMX/partials:** one Django 6+ partial endpoint and a separate-file fallback example for the supported Django 5.2 matrix.
- **Performance:** view-prepared records and a measured query budget; no demo provider that queries once per card.

Keep example data deterministic and use plain English labels. Separate deliberate demo failures from the default happy-path page so a first-time visitor sees a healthy page; provide a clearly named toggle/route for the failure-isolation scenario.

## Early-stage API cleanup (no compatibility shims)

Do this as direct removals and update every internal use, test, example, export, command, inspector field, and doc in the same change. Do not leave aliases or warning-only wrappers.

### Remove as compatibility/future-migration mechanisms

- `VisibilityContext = SlotContext` and its public export; use `SlotContext` consistently.
- `SlotSpec.aliases`, alias lookup maps, deprecated-alias warnings, inspector/catalog alias display, and their tests. Slot renames should be direct edits while there are no external adopters.
- `Stability.DEPRECATED` and deprecation-specific checks/docs. Keep only stability levels that currently affect a real contract (or remove stability entirely if it is only decorative).
- `API_VERSION`, contribution `requires`, and the version-compatibility system check. Installed apps are deployed and upgraded together; document that contract instead.
- `before`/`after` placeholder fields that only raise `NotImplementedError`. Keep numeric `weight` as the one supported ordering rule.
- The “Migration to v1”/deprecation-cycle promise. Replace with a short early-stage policy: APIs may change directly before 1.0; update host and extension apps together; no compatibility layer is retained.
- Any legacy helper aliases or old API names found during a repo-wide search. The current visible `enable_testing_mode()` escape hatch should also be reviewed: remove it if the pytest/DEBUG guard can be made explicit and simple without relying on process-wide mutable test state.

### Keep; these are capabilities, not backward shims

- Django 5.2/6.x support and the `#partial` version guard: this is current supported-version behavior, not a migration shim. Keep examples conditional by Django version.
- `SlotSpec` aliases are proposed for removal above because they specifically preserve renamed slot APIs; app autodiscovery module-name settings, startup freeze, production exception isolation, safe escaping, and request-local state are real runtime behavior, not compatibility layers.
- Do not remove `MenuItem`, `MenuGroup`, or `Action` merely because they are UI-shaped. They encode different useful navigation/action semantics. Revisit that design only as part of the explicit typed-provider API decision; do not silently turn them into untyped dictionaries.

## Execution sequence after approval

1. **Freeze scope and API decisions:** confirm provider API is in or out; confirm which stability fields remain; record the exact compatibility items removed.
2. **Make a clean API cleanup:** remove the shim fields/aliases above and repair all imports, checks, registry state, inspector/catalog output, and tests in one direct change. No deprecated forwarding names.
3. **Fix known documentation/API mismatches:** correct `ResolvedItem.url` usage, `slot_menu`’s list/children structure, Action GET/POST markup, object context passing, and startup/restart wording.
4. **Expand examples:** add the approved scenario surfaces to the example app and make intentional failures opt-in. Add integration tests for each behavior, including app removal/restart and strict behavior.
5. **Reorganize docs:** publish the scenario guide, contribution reference, visibility/security, performance/testing, diagnostics, alternatives, and new early-stage API policy. Link each scenario to its runnable example and test.
6. **Validate:** run unit/integration tests, checks, lint/types, docs build, build/install wheel, and browser smoke checks of each page plus overlay/inspector. Confirm snippets and example behavior match the final installed artifact.

## Approval gates and out-of-scope boundaries

The variable-length typed provider is included because the user explicitly identified the one-app/many-differently-configured-cards case and approved this plan by saying “proceed.” Providers are opt-in at slot declaration and checked against a host-owned type.

Do not add database-backed activation, editor-managed pages, nested arbitrary UI trees, runtime registration/reload, automatic plugin sandboxing, or a universal component system as part of this documentation pass. These are different products or materially expand the trust/performance model.

## Research references

- [Django template partials](https://docs.djangoproject.com/en/6.1/ref/templates/language/#template-partials): named fragments can be rendered with the current context and addressed as `template.html#partial`; they are fragment reuse, not cross-app contribution discovery.
- [Django Components slots](https://django-components.github.io/django-components/docs/concepts/fundamentals/slots/): caller-filled slots compose reusable components and can receive slot data; that is distinct from installed apps aggregating contributions into a host page.
- [django CMS placeholders](https://user-guide.django-cms.org/en/latest/explanation/placeholders.html) and [typed plugins](https://user-guide.django-cms.org/en/latest/explanation/plugins.html): template-defined editorial regions contain persisted, editor-managed plugin content; use this category when non-developers need page editing.
- [Wagtail hooks](https://docs.wagtail.org/en/stable/reference/hooks.html): host-defined hooks support focused extension surfaces such as listing buttons; this favors narrow contracts over a universal UI schema.
- [Wagtail StreamField blocks](https://docs.wagtail.org/en/stable-7.4.x/advanced_topics/customization/streamfield_blocks.html): typed host-rendered blocks are useful precedent for structured material, but serve editor-managed content rather than `djslots`' static app registry.
