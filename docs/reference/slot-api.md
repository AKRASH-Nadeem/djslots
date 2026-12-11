# Slot API (`SlotSpec` & `{% slot %}`)

## `declare(spec: SlotSpec) -> None`

Registers a `SlotSpec` during the `AppConfig.ready()` discovery phase (`<app>/slots.py`). Calling `declare()` after the registry is frozen raises `RegistryFrozenError`.

## `SlotSpec`

Frozen, slotted keyword-only dataclass (`@dataclass(frozen=True, slots=True, kw_only=True)`).

| Field | Type | Default | Description |
|---|---|---|---|
| `name` | `str` | *(required)* | Dotted identifier matching `^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*){2,}$` (at least 3 segments). |
| `description` | `str` | *(required)* | Non-empty human-readable description. |
| `template` | `str` | *(required)* | Non-empty Django template path (supports `#partial_name` on Django `>= 6.0`). Acts as host template or default fallback + placeholder template. |
| `allow_custom_template` | `bool` | `True` | Whether contributions may specify `Contribution.template`. Must be `False` when `render_mode == RenderMode.AGGREGATE`. |
| `render_mode` | `RenderMode` | `RenderMode.ITEM` | Rendering mode (`ITEM`, `LIST`, or `AGGREGATE`). |
| `items_key` | `str` | `"items"` | Context variable name holding `list[dict]` in `LIST` and `AGGREGATE` modes. Must be a valid Python identifier and not `"slot_ctx"` or `"is_placeholder"`. |
| `validator` | `ContextValidator \| None` | `None` | Callable validating each `dict` (`ITEM`/`AGGREGATE`) or whole `list[dict]` (`LIST`). Raises `ValueError`/`TypeError` on invalid data. |
| `context` | `Mapping[str, type]` | `{}` | Expected types for host `kwargs` passed to `{% slot %}` (checked in `DEBUG`). Frozen to `MappingProxyType`. |
| `version` | `int` | `1` | Positive-integer contract version (`>= 1`; `bool`/`float` rejected). `(name, version)` uniquely identifies a `SlotSpec`, allowing multiple versions of the same slot to coexist. |
| `stability` | `Stability` | `Stability.STABLE` | Lifecycle marker (`STABLE`, `EXPERIMENTAL`, or `DEPRECATED`). |
| `since` | `str` | `""` | Optional version string when the slot was introduced. |
| `deprecated_in` | `str` | `""` | Optional version string when the slot was deprecated (surfaced in `W020` and inspector). |
| `replacement` | `str` | `""` | Optional replacement slot name (surfaced in `W020`, inspector, and overlay popover). |
| `aliases` | `tuple[str, ...]` | `()` | Legacy slot names resolving to this canonical slot name. Multiple versions of the same slot may share aliases; each alias must match `SLOT_NAME_RE`, differ from `name`, and be unique per spec. |
| `max_contributions` | `int \| None` | `None` | Advisory limit triggering `djslots.W040` when exceeded. |
| `placeholder` | `dict \| list[dict] \| Callable \| None` | `None` | Data rendered through `SlotSpec.template` when 0 items are visible (`ITEM`: `dict` or `list[dict]`; `LIST`/`AGGREGATE`: `list[dict]`). |
| `placeholder_in_prod` | `bool` | `False` | When `True`, renders `placeholder` in production (`DEBUG=False`) as well as in `?slots=1` overlay. |
| `meta` | `Mapping[str, Any]` | `{}` | Arbitrary metadata frozen to `MappingProxyType`. |

## `RenderMode`

`class RenderMode(StrEnum)`:

- `RenderMode.ITEM = "item"`
- `RenderMode.LIST = "list"`
- `RenderMode.AGGREGATE = "aggregate"`

## `Stability`

`class Stability(StrEnum)`:

- `Stability.STABLE = "stable"`
- `Stability.EXPERIMENTAL = "experimental"`
- `Stability.DEPRECATED = "deprecated"`

## Template tag: `{% slot %}`

```django
{% load djslots %}
{% slot "slot.name" [version=1] [template="variant.html"] [**kwargs] %}
```

- Renders all visible contributions for `"slot.name"` (or `SlotSpec.placeholder` when empty and overlay/prod placeholder is active).
- `version=N` (optional): pins rendering to the declared `(name, N)` `SlotSpec` and its matching contributions. When omitted, resolves to the highest `Stability.STABLE` version (or highest declared version if none are stable).
- `template="..."` (optional): overrides `SlotSpec.template` for this specific insertion (`Contribution.template` still takes precedence when `allow_custom_template=True`).
- `**kwargs`: forwarded to `SlotContext.kwargs` (excluding `template` and `version`).
