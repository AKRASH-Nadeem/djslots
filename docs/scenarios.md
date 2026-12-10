# UI extension scenarios

`djslots` is for server-rendered Django pages where independently maintained installed apps need a predictable place to add UI. The host owns the page layout and slot contract; installed apps contribute at startup. Contributions are trusted Python code and are not editable by site users.

## Choose the extension shape

| Need | Use | Contract owner |
| --- | --- | --- |
| A plugin owns a complete panel or fragment | `TemplateContribution` | Plugin markup, host placement |
| Several fragments share a file on Django 6+ | `TemplateContribution` with `template.html#partial` | Plugin templates |
| An app contributes a variable number of cards, tabs, or badges | `DataProviderContribution` + host-declared `data_type` | Host data shape and markup |
| Host controls link/button markup and plugin supplies navigation or actions | `MenuItem`, `MenuGroup`, `Action` | Host interaction markup |
| A truly dynamic HTML fragment cannot be expressed as a template | `CallableContribution` returning `format_html()` output | Plugin callable; use sparingly |
| Site editors need persisted drag/drop page content | Use a CMS such as Wagtail or django CMS | CMS/editor model |
| Reusable component call-site fills | Use Django partials or a component library | Component caller |

## Scenarios covered in the runnable CRM

The example project in `example_project/` exercises:

- Host-declared navigation and detail/dashboard extension points filled by CRM, billing, ticketing, and monitoring apps.
- Deterministic ordering across apps; equal weights are resolved by contribution ID. Data items additionally sort by provider weight, item weight, provider ID, and item key.
- Fixed HTML panels, Django 6 partial contributions, typed variable-length cards, and safe inline row fragments.
- A provider returning multiple distinct values, another app contributing a differently styled card, and an empty provider result when ticket metrics are disabled (`/?ticket_metrics=0`).
- Request/object context, custom feature policy, a past-due customer panel and row action, grouped navigation, active link state, and empty group pruning.
- GET and CSRF-protected POST actions. These only shape UI; the destination view must enforce authorization itself.
- Placeholder behavior, strict versus isolated failures, the debug overlay/inspector, slot catalog commands, and query-budget testing.
- Django partial endpoint behavior on Django 6+, while standard separate template files remain the Django 5.2-compatible option.

The complete walkthrough is in [the example project guide](example-project.md). Examples intentionally avoid a Cartesian product of every gate on every contribution; the unit tests isolate the relevant gate and failure contracts.

The example route `/dashboard-summary/` serves a full page for normal requests and a fragment for `HX-Request: true`. On Django 6+, it addresses a named partial; on Django 5.2, it returns a standalone fragment template. The overlay suppresses its script on HX requests so it does not pollute partial responses.

## Good contribution habits

- Give each contribution a stable, unique `app_label.name` ID. Use weight for ordering, not registration order.
- Keep declarations static at startup. Do not register from a request, perform registry mutation at runtime, or use a slot as an arbitrary nested component tree.
- Preload query data in views/services. Providers and templates should not cause one query per item. Use `assert_no_lazy_queries()` or `assert_contribution_contract()` in tests.
- Return immutable host contract instances through data providers. Give keys unique per provider and return an empty iterable when there is nothing to display.
- Pass only the context a slot contract documents. Avoid broad, implicit access to unrelated view state.
- Use visibility for presentation only. Enforce permissions and tenant/object policy again in the destination view.
- Prefer separate templates over callable HTML. `CallableContribution` is an escape hatch for trusted code and must use safe Django formatting helpers.
- Keep extensions small and optional. If removing an app should remove its UI, remove it from `INSTALLED_APPS` and restart/redeploy so autodiscovery builds a new snapshot.

## Where this is not the right tool

`djslots` does not provide runtime plugin installation, template sandboxing, editor-managed content, arbitrary page-builder layouts, client-side widgets, or a universal schema for every UI control. For those needs, use a CMS, component framework, or focused Django hook. It does not remove host ownership: the host still declares slots, shared data contracts, and interaction semantics.
