# Contributions

Apps contribute to declared slots in `ui.py` using `contribute(...)`.

## Contribution Types

- **`TemplateContribution`**: Renders a Django template (or `#partial` on Django 6.0+) with optional `context_fn(SlotContext) -> dict`.
- **`CallableContribution`**: Calls `render(SlotContext) -> SafeString` (must return `SafeString`).
- **`MenuGroup`**: Named group container (`slug`, `label`, `weight`) for `{% slot_menu %}`.
- **`MenuItem`**: Navigation item (`label`, `url_name` or `href`, `icon`, `group`, `weight`) for `{% slot_items %}` / `{% slot_menu %}`.
- **`Action`**: Action button/link (`label`, `url_name` or `href`, `method`, `weight`) for `{% slot_items %}`.

## Ordering & Weights

Contributions in the same slot are ordered by ascending `weight` (default `100`).

## Failure Isolation

- When `STRICT=False` (default in production), a failing contribution logs an error, emits the `contribution_failed` signal, and renders `""` (or an inline error box when `DEBUG=True`) without crashing the page.
- When `STRICT=True` (default in `DEBUG=True` unless overridden), exceptions propagate immediately so bugs are caught during development.
