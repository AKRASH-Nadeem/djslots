# Contributions API (`Contribution` & `SlotContext`)

## `contribute(contribution: Contribution) -> None`

Registers a `Contribution` during the `AppConfig.ready()` discovery phase (`<app>/ui.py`). Calling `contribute()` after the registry is frozen raises `RegistryFrozenError`.

## `Contribution`

Frozen, slotted keyword-only dataclass (`@dataclass(frozen=True, slots=True, kw_only=True)`).

| Field | Type | Default | Description |
|---|---|---|---|
| `id` | `str` | *(required)* | Unique identifier prefixed with an installed app label (`"<app_label>.<name>"`). |
| `slot` | `str` | *(required)* | Target `SlotSpec.name` (or registered alias). |
| `template` | `str` | `""` | Custom template override (allowed only when `SlotSpec.allow_custom_template=True`; `#partial` requires Django `>= 6.0`). |
| `context_fn` | `Callable[[SlotContext], dict \| list[dict]] \| None` | `None` | Context builder returning `dict` or `list[dict]`. Required for `RenderMode.LIST` and `RenderMode.AGGREGATE`. |
| `version` | `int \| str \| None` | `None` | Contract version constraint (`None` = binds to the slot's default version; integer or operator specifier matches against all declared versions of the slot). |
| `allow_experimental` | `bool` | `False` | Set `True` to acknowledge `Stability.EXPERIMENTAL` slots and suppress `djslots.W030`. |
| `weight` | `int` | `100` | Deterministic sort key (sorted ascending by `(weight, id)`). |
| `feature` | `str` | `""` | Feature flag name checked via `DJSLOTS["FEATURE_CHECKER"]` or the built-in auto-detecting checker. |
| `permissions` | `tuple[str, ...]` | `()` | Required Django permissions (`"<app_label>.<codename>"`). |
| `visible` | `Callable[[SlotContext], bool] \| None` | `None` | Custom visibility predicate evaluated after `models`, `permissions`, and `feature`. |
| `models` | `tuple[str, ...]` | `()` | Allowed `<app_label>.<model_lower>` values matched against `ctx.kwargs.get("object")`. |

## `SlotContext`

Frozen, slotted dataclass passed to `visible`, `context_fn`, callable `placeholder`, and templates (`slot_ctx`):

| Attribute / Method | Type | Description |
|---|---|---|
| `request` | `HttpRequest` | Current Django `HttpRequest`. |
| `kwargs` | `Mapping[str, Any]` | Keyword arguments passed to `{% slot %}` (excluding `template` and `version`). |
| `template_context` | `Context` | Active Django template `Context`. |
| `slot_version` | `int` | Target `SlotSpec.version` (defaults to `1` for undeclared slots). |
| `is_placeholder` | `bool` | `True` when rendering `SlotSpec.placeholder`, `False` for real contributions. |
| `slot_name` | `str` | Canonical or invoked slot name for the current render (defaults to `""`). |
| `spec` | `SlotSpec \| None` | Resolved `SlotSpec` for the current render (exposes `spec.meta`, `spec.render_mode`, etc.). |
| `__getitem__(key)` | `Any` | Looks up `key` in `kwargs` first, then falls back to `template_context[key]`. |
| `get(key, default=None)` | `Any` | Safe lookup in `kwargs`, then `template_context.get(key, default)`. |
