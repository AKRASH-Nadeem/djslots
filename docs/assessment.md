# `djslots` production and product assessment

**Assessment date:** 10 December 2026
**Scope:** repository code, current documentation, examples, tests/benchmarks (inspection only), and the neighboring Django approaches linked below.

> **Assessment snapshot:** this document records the initial repository review. References to removed APIs describe the baseline before the approved implementation update.

## Executive view

`djslots` is not useless. It addresses a real but fairly specific problem: a modular Django product has a host-owned page and separately maintained first-party apps that need to add small UI sections without making the host import or name each app. Django gives apps a way to contribute Python, templates, and tags, but it does not define a standard cross-app UI extension registry. A small, static-at-startup registry can be useful here.

The present project is a credible alpha prototype, not yet a production-grade general plugin platform. Its strongest idea is the **host-owned extension contract plus independent app contributions**. Its weakest product framing is “WordPress-like”: WordPress implies user-installed plugins, runtime activation, editor-controlled content, and a broad hook ecosystem. `djslots` has none of those; it discovers trusted Python apps at startup. Describe it as a **static UI extension-point registry for modular Django applications**.

The project should continue only if it is narrowed to that use case. It should not try to become a CMS or a replacement for component libraries. The clearest initial customer is a modular monolith/internal SaaS platform with a handful of first-party apps contributing an action, summary card, or sidebar panel to shared host screens.

## What the code currently provides

The implementation has a recognizable and mostly coherent lifecycle:

1. `AppConfig.ready()` reads settings, autodiscovers each installed app's `slots.py` and `ui.py`, and freezes a registry snapshot.
2. A host declares a named `SlotSpec`; templates render it with `{% slot %}`, `{% slot_items %}`, or `{% slot_menu %}`.
3. Apps contribute template/callable renderers or structured menu/action records. Contributions are sorted once by `(weight, id)` and filtered per request.
4. Rendering supports visibility predicates, permission/feature checks, per-contribution context, failure isolation, diagnostics, and Django 6 partial addressing.

Good foundations include immutable contribution dataclasses, a frozen sorted snapshot, explicit accepted kinds, no runtime database dependency, system checks, a useful sample project, an explicit warning that extensions execute trusted in-process Python, and a distinction between rendered HTML and structured menu/action data.

### Multiple cards and per-card context

The specific concern in the prompt is **partially solved already**. Multiple apps can contribute separate `TemplateContribution`s to one slot, and each can supply its own `context_fn`; it can therefore pass a color, icon, label, or other per-contribution value to its template. `MenuItem` and `Action` also already carry `icon` and other presentation data.

What is missing is the common case where **one app has a variable number of cards**, for example one card per account metric or one card for each configured integration. The registry currently models one static contribution as one renderer. A plugin must either register a fixed number of contributions at startup, make one template loop over a collection it fetched itself, or use a callable escape hatch. There is no typed, documented “provider returns N card records” contract, no shared card schema, and no first-class per-item key/config/identity. The `context_fn` recipe had referred to nonexistent `ctx.extra`; it now uses `ctx.get("object")` or `ctx.kwargs`.

## Django's actual gap, and what partials do

Django 6.0 added `{% partialdef %}` and `{% partial %}` for defining and reusing named fragments in a template, with `template.html#partial_name` addressing for loader/include/render APIs. The partial uses the current template context. This is a template organization and fragment-rendering feature; it does **not** discover extensions from installed apps, establish host/plugin ownership, merge contributions, define ordering or visibility, or validate that a plugin target exists. `djslots` and partials are complementary: a plugin can contribute a partial as one implementation detail, while `djslots` decides which installed app contributes to a host extension point.

Partials do reduce file fragmentation and are especially useful for HTMX-style partial responses. They do not make a fragment a typed component boundary: the fragment can see the surrounding context, and the project still needs a convention for its inputs. Similar limits apply to `{% include %}`. Template inheritance blocks provide overridable structure, but a single inheritance chain is awkward for aggregating several independent contributors. Template loader precedence can resolve competing template names, but it selects a template; it does not compose all providers. None of these built-ins is a cross-app contribution protocol.

There are two nearby product categories that should not be conflated:

| Need | Existing fit | Difference from `djslots` |
| --- | --- | --- |
| Reuse a fragment or return a fragment for HTMX | Django 6 partials, `{% include %}` | Local template reuse; no installed-app contribution registry |
| Reusable, parameterized components with caller-filled slots | `django-components`, `django-cotton` | Component composition and inputs; a caller normally names/renders the component rather than independent apps registering page contributions |
| Editor-authored page regions and nested content plugins | django CMS placeholders/plugins or Wagtail page/stream-field patterns | Persisted editorial content, editor workflows, and CMS concepts; much heavier than static code-defined UI extensions |
| Add an item to a particular Wagtail admin surface | Wagtail hooks | Mature, targeted hooks inside Wagtail; not a general-purpose host-page registry |
| Independent trusted Django apps contribute to host-owned screens | `djslots`' intended niche | Registry and contract are the product |

The honest limitation is that Django intentionally leaves application architecture to the project: it offers app discovery and template mechanisms, but not a universal “plugin contributes a card to this page” API. That is the gap `djslots` can own.

## Code and configuration findings

The initial assessment was static. The targeted regression changes below were then tested separately; no performance benchmark was run.

### High priority before production

1. **Visibility memoization could return the wrong answer for object-aware checkers.** Before this implementation pass, `RequestSlotsState` cached permission results by permission string and feature results by feature key for the whole request, even though configured hooks receive `SlotContext`. This pass removes memoization for custom hooks while preserving default Django permission memoization, with regression tests for two objects in one request.
2. **Action URL validation was too permissive for its documented guarantee.** `Action.href` accepted any value beginning with `/`, including protocol-relative `//other-host/path`. This pass rejects protocol-relative URLs, backslashes, whitespace padding, and control characters, while retaining relative paths and explicit HTTP(S) URLs; regression tests cover these cases.
3. **Slots do not provide a first-class data-provider/card-list contract.** This blocks the most natural “one app contributes N configured cards” use case and encourages querying/rendering logic in templates or arbitrary callable HTML. Add a typed provider that returns structured records and keep the host responsible for the outer markup, or deliberately defer it and narrow supported examples to one contribution per panel. The provider contract should say who owns querying, ordering, per-item visibility, empty state, IDs, and rendering.
4. **UI-only gates can be mistaken for authorization.** The docs do warn that visibility is not authorization; retain that prominently. In particular, use object-level policy in the view or a deliberate object-aware visibility hook, and do not imply a `permissions` tuple protects a linked endpoint.

### Medium priority correctness and usability

- The `context_fn` recipe referenced `ctx.extra`, which does not exist. It now uses the supported `ctx.get("object")` API.
- The request context processor is described as required and enforced with a system error, while slot tags directly index `context["request"]`. Request-less template rendering remains unsupported; keep the hard requirement clear and ensure test/helper APIs always inject it.
- Slot aliases were removed in the follow-up cleanup. Slots now resolve only by canonical name, so renames are direct coordinated edits before 1.0.
- `SlotSpec.max_contributions` currently produces a warning after startup, not a hard cap. The name reads as enforcement. Rename to an expected-count warning or make it an explicit strict check; do not present it as a runtime safety limit.
- The DEBUG renderer counts SQL per contribution, but it cannot prevent N+1 queries. A provider/card-list API should make batched query ownership explicit; diagnostics can identify work but cannot make arbitrary plugin rendering cheap.
- `slot_items` and `slot_menu` use a `request` from template context even if the caller only wants data. Ensure the published test helper and documented invocation match this requirement.
- `Action.method="post"` is only returned as data; templates must render a CSRF-protected POST form. Document a safe rendering recipe and do not make it look like a GET anchor can carry a POST action.
- `requires` checks reject versions greater than the current API version, which is consistent with treating the field as a minimum required API. Document that meaning directly; if the intended meaning is exact compatibility, replace it with an explicit supported version range.
- `django>=5.2` is unbounded even though the project declares a tested version matrix and Django internals/partials vary by version. Consider tested upper bounds for pre-1.0 releases or a regular CI/release policy that catches new Django versions before claiming support.
- The test matrix and development commands claim broad coverage, but the benchmark comparing render strategies is a hand-run script and the pytest benchmarks only cover selected scenarios. Publish measured environment/results before making speed claims. No speed claim should compare to “one context processor call” without also including normal page template rendering and template-loader caching.

### Product/docs misconfiguration or overclaim risk

- “WordPress-like”, “zero host template edits”, and “add/remove app and restart” need boundaries. A host must add the slot tag once, define its contract, supply data/HTML expectations, and deploy the contributing app. This is **zero per-plugin edits after the host publishes an extension point**, not zero host work.
- “Failure isolation” catches ordinary exceptions, but a plugin still shares the process, database connections, memory, and CPU. It is fault containment at the rendered contribution boundary, not sandboxing or resource isolation.
- “No database tables” is accurate for the package itself, but plugins may need their own models and migrations. Avoid presenting this as a property of the whole extension system.
- Documentation currently advertises Django 6.1 and Python 3.14. Keep such version badges, package classifiers, and nox matrix synchronized with versions the project actually installs and verifies in CI.
- The repository had pre-existing user edits in README/docs/assets when this review started. This assessment was added as a new file and those edits were left untouched.

## Performance and caching position

A startup-frozen registry is a sound choice for this niche. It avoids a database lookup and registry mutation on the request hot path, and sorting once is better than sorting per render. The central cost is still contributed work: visibility callbacks, permission checks, URL reversals, template rendering, and queries. With `N` contributions, slot resolution is at least O(N); that is reasonable for a small bounded set, but should be measured at realistic counts and with realistic templates.

Production-grade performance should mean:

- no database or filesystem discovery during each request;
- template loader caching configured according to Django's deployment guidance;
- no implicit ORM access in a template/card renderer;
- batching owned by the view/provider, with a documented way to pass prefetched data to each item;
- request-local memoization only for values whose semantics are actually request-global;
- an explicit contribution-count budget and benchmark scenarios (empty slot, 5/20/100 renderers, 100 actions, visible vs hidden, DB-backed provider), reporting both wall time and query count;
- debug instrumentation disabled on the production path, as it largely is today.

Do not cache rendered HTML inside `djslots` as an early optimization. Correct fragment caching needs keys for user permissions, tenant, object, locale, feature flags, and plugin state; getting any of those wrong can leak data. Prefer ordinary Django fragment caching in the owning app with an explicit cache key, or leave caching to the host.

## Recommended product direction

### Keep the core narrow

Target **code-defined extension points in modular Django applications**, especially first-party app suites and internal platforms. Call it UI extension slots or extension points. Avoid promising a marketplace, arbitrary third-party plugin safety, a page builder, or end-user customization.

### Make the host contract useful

Treat each `SlotSpec` as an API: document the visual role, accepted contribution kinds, context inputs and types, ordering semantics, stability/deprecation policy, maximum expected count, and examples. Add a catalog output useful in CI and developer tooling. Require explicit slot names and keep the host's template markup/styling ownership clear.

### Add one missing capability based on evidence

Before expanding the public API, validate the variable-card case with a few real adopters. If it recurs, add a **typed data contribution/provider** (for example, a provider that returns zero or more immutable `CardItem` records) separate from HTML rendering. The host template would render each item through its own card partial/component, taking `title`, `icon`, `tone`, URL/action, and stable item key. Provider output should be materialized once per slot render, be deterministic, have a documented ordering rule, and accept preloaded data from the view. Make callbacks return data, not arbitrary HTML. Keep a separate template contribution for a plugin that genuinely owns its own panel markup.

This path cleanly handles “one app adds multiple cards with different colors/icons” without forcing one registration per card, while preserving host design consistency. It also avoids turning `djslots` into a template component framework. The host should own the card shell and approved style tokens; plugins supply semantic `tone` values rather than arbitrary CSS.

Do **not** start with dynamic runtime registration, database-managed plugin activation, nested slots, arbitrary ordering graphs, async rendering, or an editor UI. Those features add invalidation, security, cache, and operational complexity without establishing that the static use case has adoption.

## Adoption test and decision gate

Run a small pilot against 3–5 real modular Django projects (not only the example app). Ask each adopter to move one existing cross-app UI hook and one multi-card surface. Record:

- host-template changes before and after the first extension point;
- lines of glue code and number of imports/couplings removed;
- whether a contributor needs HTML ownership or only structured card data;
- query count and render time at actual contribution counts;
- ordering, visibility, testing, and debugging gaps;
- whether teams would keep the package after the experiment.

Proceed toward 1.0 only if several independent projects use the static registry and can explain why ordinary template inclusion/components or a small local hook registry were insufficient. If pilots mostly need reusable components, recommend `django-components`/`cotton`. If they need editor-managed content, recommend a CMS. If they want a single project-specific extension registry, the best answer may be a short local implementation rather than a package.

## Research sources

- [Django 6.0 release notes: Template Partials](https://docs.djangoproject.com/en/6.0/releases/6.0/#template-partials)
- [Django 6.1 template language: partials](https://docs.djangoproject.com/en/6.1/ref/templates/language/#template-partials)
- [Django 6.0 built-in template tags: `partial` and `partialdef`](https://docs.djangoproject.com/en/6.0/ref/templates/builtins/#partial)
- [Django 6.0 template API and loaders](https://docs.djangoproject.com/en/6.0/ref/templates/api/)
- [Django Components: slots](https://django-components.github.io/django-components/docs/concepts/fundamentals/slots/)
- [Django CMS: placeholders](https://user-guide.django-cms.org/en/latest/explanation/placeholders.html)
- [Django CMS: plugins](https://user-guide.django-cms.org/en/latest/explanation/plugins.html)
- [Wagtail hooks](https://docs.wagtail.org/en/stable/reference/hooks.html)
