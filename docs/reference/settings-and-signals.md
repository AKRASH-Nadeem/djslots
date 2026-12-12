# Settings & signals

## `DJSLOTS` configuration

Configured via a dictionary in Django `settings.py` and resolved once at `AppConfig.ready()` into `djslots.conf`:

```python
DJSLOTS = {
    "DEBUG_OVERLAY": True,
    "STRICT": None,
    "UI_MODULE_NAME": "ui",
    "SLOTS_MODULE_NAME": "slots",
    "MAX_SLOT_RENDERS_PER_REQUEST": 50,
    "PERMISSION_CHECKER": None,
    "FEATURE_CHECKER": None,
}
```

| Key | Type | Default | Description |
|---|---|---|---|
| `DEBUG_OVERLAY` | `bool` | `True` *(only active when `settings.DEBUG=True`)* | Enables `<!--djslots:start-->` comments, `?slots=1` overlay, and N+1/alias warnings. |
| `STRICT` | `bool \| None` | `None` *(defaults to `settings.DEBUG`)* | When `True`, contribution errors raise; when `False`, errors are isolated, logged, and signaled. |
| `UI_MODULE_NAME` | `str` | `"ui"` | Module name autodiscovered across `INSTALLED_APPS` for `contribute()`. |
| `SLOTS_MODULE_NAME` | `str` | `"slots"` | Module name autodiscovered across `INSTALLED_APPS` for `declare()`. |
| `MAX_SLOT_RENDERS_PER_REQUEST` | `int` | `50` | Threshold after which `render_slot_debug` logs a loop/N+1 warning once per request. |
| `PERMISSION_CHECKER` | `Callable \| str \| None` | `None` | Custom hook `(user, perm, ctx) -> bool` (callable or dotted import path). When `None`, uses `_perm_cache` if `ModelBackend` is the sole auth backend, or `user.has_perm(perm)` when custom backends (`django-rules`, `django-guardian`) are configured. |
| `FEATURE_CHECKER` | `Callable \| str \| None` | `None` | Custom hook `(feature, ctx) -> bool` or `(feature, ctx, contribution) -> bool`. When `None`, auto-detects `django-waffle`, `django-flags`, `django-constance`, and `openfeature-sdk` if installed. |

## Signals (`djslots.signals`)

### `contribution_failed`

Django `Signal` emitted whenever a contribution fails inside the non-`STRICT` failure boundary.

**Keyword arguments:**

- `sender`: `Contribution` class
- `contribution`: Failing `Contribution` instance
- `slot`: `str` slot name
- `exc`: Raised `Exception` instance
- `request`: Active `HttpRequest`
