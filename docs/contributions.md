# Contributions

Apps contribute to declared slots in `ui.py` using `contribute(...)`.

## Contribution shapes

`djslots` supports three contribution shapes:

- **Rendered HTML:** `TemplateContribution` loads a Django template and optionally adds values from `context_fn(SlotContext) -> dict`. On Django 6+, the template may address a named partial as `file.html#partial_name`. `CallableContribution` is an escape hatch that returns `SafeString`.
- **Typed host-rendered data:** `DataProviderContribution` can return zero or many immutable `DataItem` records. The slot declares a `data_type`; the host template owns markup, and every record is checked against that type. This fits variable numbers of cards, tabs, badges, or rows with app-specific values while retaining a host-controlled visual contract.
- **Structured navigation and actions:** `MenuGroup`, `MenuItem`, and `Action` provide URL reversal, ordering, visibility, grouping, active-route state, and GET/POST intent. `{% slot_items %}` and `{% slot_menu %}` resolve these records into `ResolvedItem` values; the host template owns their HTML and CSS.

The navigation/action records are deliberately specialized because they carry URL and interaction semantics. Use typed providers for collections of host-rendered UI data; use a template contribution when an app must own the complete markup.

## Public record reference

| Type | Required values | Optional values | Resolution behavior |
| --- | --- | --- | --- |
| `TemplateContribution` | `id`, `slot`, `template` | `context_fn`, `weight`, `feature`, `permissions`, `models`, `visible` | Loads and renders the named template; Django 6+ accepts `path.html#partial`. |
| `CallableContribution` | `id`, `slot`, `render(SlotContext) -> SafeString` | `weight`, `feature`, `permissions`, `models`, `visible` | Runs trusted Python and returns safe HTML. Prefer templates. |
| `DataProviderContribution` | `id`, `slot`, `provide(SlotContext) -> Iterable[DataItem]` | `weight`, `feature`, `permissions`, `models`, `visible` | Materializes one provider result per `slot_data` render, validates each value against the slot's `data_type`, then sorts it. |
| `DataItem` | `key`, `value` | `weight` | Immutable provider result; keys are unique within a provider. |
| `MenuItem` | `id`, `slot`, `label`, `url_name` | `url_args`, `icon`, `group`, active route fields, shared visibility fields, `weight` | Resolves a route and active state for host markup. |
| `MenuGroup` | `id`, `slot`, `label`, `slug` | `icon`, shared visibility fields, `weight` | Groups menu items by `slug`; groups with no visible children are pruned. |
| `Action` | `id`, `slot`, `label`, and either `url_name` or `href` | `url_args`, `method`, `icon`, `confirm`, shared visibility fields, `weight` | Resolves a URL; POST intent must be rendered as a CSRF-protected form. |

Every `id` should be globally unique and start with an installed app label, for example `billing.customer_balance`. Each slot controls accepted classes with `kinds`; generic UI data providers must be listed explicitly and require `data_type`. `SlotContext` exposes `request`, slot `kwargs`, `template_context`, `get(key, default)`, and mapping-style lookup. `context_fn` returns a dictionary whose values are temporarily pushed into the contributed template.

Choose based on ownership:

- Use a template contribution when the contributing app owns the full panel markup.
- Use `DataProviderContribution` when an app contributes a variable number of values but the host owns the presentation. Define a shared immutable data type in the host contract, return an empty iterable when there is nothing to show, and use unique keys per provider.
- Use structured menu/action records when the host owns markup and the item needs navigation/action behavior.
- Use Django partials inside a contribution when the plugin wants named reusable fragments. Partials organize fragments; they do not register contributions across apps.

## Ordering & Weights

Contributions in the same slot are ordered by ascending `weight` (default `100`).

The current registry sorts contributions by `(weight, id)` at startup. Data items are sorted by `(provider weight, item weight, provider id, item key)`. Use integer weights for deterministic ordering.

## Failure Isolation

- When `STRICT=False` (default in production), a failing contribution logs an error, emits the `contribution_failed` signal, and renders `""` (or an inline error box when `DEBUG=True`) without crashing the page.
- When `STRICT=True` (default in `DEBUG=True` unless overridden), exceptions propagate immediately so bugs are caught during development.
