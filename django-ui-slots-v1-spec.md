# djslots V1: Implementation Specification

> **Working name:** `djslots` (verify PyPI/GitHub availability first)
> **Spec version:** 1.0-draft · **Date:** 4 Dec 2026
> **Parent document:** `django-ui-slots-architecture.md` (the decision record). This spec *implements* that record under three binding decisions below.
> **Audience:** you (implementer). Written so each section can become an issue/milestone.

---

## 0. Binding decisions

| # | Decision | Consequence for V1 |
|---|---|---|
| 1 | **Django 5.2+** | Floor is 5.2 LTS. No Django-6-only APIs on the core path. 6.x features are *feature-detected extras*. CI matrix covers 5.2, 6.0, 6.1 (+6.2 when released). |
| 2 | **Protocol only** | No CSS, no component library, no theme adapters. The host owns all markup. The package ships data classes, a registry, a template tag, checks, and tooling. |
| 3 | **Installed means active** | Presence in `INSTALLED_APPS` = active. **No runtime toggles, no DB, no visibility-policy hook** in V1. Per-request *permission/predicate* filtering still exists (that's authorization, not toggling). |

Derived scope cuts (these are *deliberate*; each removes complexity that decisions 2 and 3 no longer justify):

- ❌ Fragment caching (D8 in the parent doc): **deferred**. Not justified without a measured need.
- ❌ `VisibilityPolicy` hook / `contrib.toggles`: **cut**.
- ❌ Asset collection (JS/CSS), CSP nonce plumbing: **deferred to V1.1**. V1 documents how hosts load assets themselves. (Reason: the ordering problem has no cheap correct answer; shipping a half-answer in V1 would freeze a bad API.)
- ❌ `Panel` kind / consistency components: **cut** (decision 2).
- ❌ `before=`/`after=` ordering: **reserved keywords, not implemented**.
- ❌ Jinja2 backend: **unsupported** (DTL only).
- ❌ Template partial addressing (`file.html#partial`): **deferred to V1.1** as a feature-detected extra (works on 6.0+, absent in 5.2, see §3.4).

---

## 1. Empirical findings (replaces [VERIFY] items from the parent doc)

These were tested for this spec on **Django 5.2.20 and Django 6.1.4, Python 3.12**, with the cached template loader enabled and a counting context processor.

### 1.1 The context-processor trap is real (parent D6: confirmed)

Rendering 3 contributions on one page:

| Strategy | Context processor invocations | Output correct? |
|---|---|---|
| **A.** `render_to_string(tpl, ctx, request=request)` per contribution | **4** (1 for page + 1 per contribution) | ✅ |
| **B.** `get_template(name).template.render(context)` inside `with context.push(extra)` | **1** | ✅ (processor vars + `request` visible) |
| **C.** `template.render(context.new({...}))` | 1 | ❌ **Processor values and `request` are silently dropped** (`[||c]`) |

Same results on 5.2 and 6.1. Consequences:

- **Strategy B is mandatory** for V1. A is forbidden. **C is a trap that looks like an optimisation**: a contributor "fixing" B into C would break every template using `request`/`user`/`perms` with no error. We pin this with a regression test (§11).
- Crude timing (300 pages × 50 contributions, a *trivial* processor): A ≈ 0.29 s vs B ≈ 0.17 s on 5.2; A ≈ 0.31 s vs B ≈ 0.18 s on 6.1, so **B is ~40% faster even with a near-free processor.** Real projects have heavier processors (auth, messages, site settings), so the real gap is larger. These are indicative numbers from one machine, **not a benchmark**; the proper harness is milestone M3.

### 1.2 Partials

- On **5.2**: `get_template("a.html#card")` → `TemplateDoesNotExist`. So partial addressing **cannot** be in the core.
- On **6.1**: it works, returns a template object with `.template`, and **`context.push()` rendering works with partials** (`[/p/|x]`, request visible). So the V1.1 extra can reuse the same render path. 

### 1.3 Still unverified (do not rely on; test in M1)

- `ModelBackend` permission caching across repeated `has_perm` calls in a request (parent D14). Believed true, untested here.
- Behaviour with custom auth backends.
- PostgreSQL transaction poisoning when a contribution's query fails inside `atomic` (parent D7). Well-known Django/psycopg behaviour, but untested for this package.

---

## 2. V1 goals and acceptance criteria

V1 is done when **all** are true:

| ID | Criterion | Verified by |
|---|---|---|
| A1 | Installing an app that has a `ui.py` changes the host UI with **zero template edits** | Example project integration test |
| A2 | Empty slot: no allocation beyond the dict lookup; **0 DB queries** from the framework in any scenario | `assertNumQueries` + benchmark |
| A3 | Context processors run **exactly once per page** regardless of contribution count | Counting-processor test (the §1.1 experiment, as a permanent test) |
| A4 | A raising contribution never breaks the page in prod mode; raises in DEBUG/tests | Test matrix on `STRICT` |
| A5 | Contributions to undeclared slots, duplicate IDs, bad URL names, missing templates fail `manage.py check` | Checks tests |
| A6 | Debug overlay shows slot boundaries **without changing layout**; emits **nothing** when `DEBUG=False` | Output-diff tests |
| A7 | `list_slots` and `export_slot_catalog` produce correct, deterministic output | Golden-file tests |
| A8 | Passes on Django {5.2, 6.0, 6.1} × Python {3.12, 3.13, 3.14} | CI matrix |
| A9 | Overhead vs hand-written `{% include %}` is measured and published | `benchmarks/` + docs page |
| A10 | A new plugin author can contribute a menu item and a panel in < 30 minutes using only the guide | Self-test + one outside reviewer |

---

## 3. Supported environment

- **Python:** ≥ 3.12. (Django 5.2 supports 3.10–3.13; we deliberately narrow to 3.12+ to cut the matrix and match Django 6.x. Trade-off: excludes 5.2 users on Python 3.10/3.11. Accepted; revisit if real users ask.)
- **Django:** ≥ 5.2. Dependencies: **Django only.**
- **Template engine:** Django Template Language backend only.

### 3.1 Required settings (enforced by system checks)

- `django.template.context_processors.request` in the DTL context processors (E010).
- `django.contrib.auth` + `django.contrib.contenttypes` installed (permissions use `request.user`).

### 3.2 Version gating policy

Feature-detect with `hasattr`/`try: import`, **never** compare `django.VERSION` tuples (Django moves to calendar versioning from 2028).

### 3.3 Configuration (`settings.DJSLOTS`, all optional)

```python
DJSLOTS = {
    "STRICT": None,          # None → True if DEBUG else False; True re-raises contribution errors
    "DEBUG_OVERLAY": True,   # only effective when DEBUG is True
    "UI_MODULE_NAME": "ui",  # autodiscovered module per app
    "SLOTS_MODULE_NAME": "slots",
    "MAX_SLOT_RENDERS_PER_REQUEST": 50,   # DEBUG N+1 warning threshold
}
```

All values are resolved **once** at `ready()` into module constants (`conf.py`). No `django.conf.settings` access on the hot path.

### 3.4 Partials (V1.1 preview, not in V1)

Reserve the syntax now: a template string containing `#` is **rejected in V1 with a clear error** ("partial addressing arrives in V1.1; requires Django ≥ 6.0"), so enabling it later is not breaking.

---

## 4. Public API (the contract, ⚠️ hard to change after 1.0)

Everything importable from `djslots`. Nothing else is public.

```python
from djslots import (
    declare, contribute,                 # registration functions
    SlotSpec, Stability,                 # declaration types
    MenuItem, MenuGroup,                 # navigation data
    Action,                              # buttons/links
    TemplateContribution,                # template-backed UI
    CallableContribution,                # escape hatch
    API_VERSION,
)
from djslots.testing import ...          # §11
```

### 4.1 `SlotSpec` (host declares; lives in `<app>/slots.py`)

```python
@dataclass(frozen=True, slots=True, kw_only=True)
class SlotSpec:
    name: str                              # regex: ^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*){2,}$  e.g. "crm.customer.detail.sidebar"
    description: str                       # required; feeds the catalog
    kinds: frozenset[type] = ALL_KINDS     # allowed contribution classes
    context: Mapping[str, type] = {}       # names the host promises to pass (request is always implicit)
    stability: Stability = Stability.STABLE
    since: str = "0.1"                     # host version
    aliases: tuple[str, ...] = ()          # deprecated names that still resolve
    max_contributions: int | None = None
```

`layout_hint` from the parent doc is **cut** (YAGNI; overlay doesn't need it).

### 4.2 Contribution base fields (all kinds)

```python
id: str                    # "app_label.local_name"; must start with the declaring app's label (check E007)
slot: str
weight: int = 100          # ascending; ties broken by id (deterministic)
permissions: tuple[str, ...] = ()           # ALL required (AND); checked with user.has_perm
visible: Callable[[VisibilityContext], bool] | None = None
models: tuple[str, ...] = ()                # "app_label.modelname" lowercase; matches slot kwarg `object` (see 4.5)
requires: int | None = None                 # min djslots.API_VERSION
before: None = None; after: None = None     # reserved; anything but None → NotImplementedError
```

Contributions are **frozen dataclasses**: immutable, hashable, safe to share across threads (cached-loader requirement).

### 4.3 Kinds

| Kind | Extra fields | Rendering |
|---|---|---|
| `MenuItem` | `label: str \| lazy`, `url_name: str`, `url_args: tuple = ()`, `icon: str = ""`, `group: str \| None` | **Not rendered by the tag.** Consumed as data by `{% slot_items %}` (§6.3) or the menu API |
| `MenuGroup` | `label`, `icon`, `slug` | Data only |
| `Action` | `label`, `url_name` *or* `href`, `method: "get"\|"post" = "get"`, `icon`, `confirm: str \| None` | Data only; host template renders buttons |
| `TemplateContribution` | `template: str`, `context_fn: Callable[[SlotContext], dict] \| None` | Rendered with Strategy B (§7.2) |
| `CallableContribution` | `render: Callable[[SlotContext], SafeString]` | Called directly; return type must be `SafeString` |

**Why data kinds aren't rendered by the tag:** decision 2 says the host owns markup. `MenuItem`/`Action` are consumed by the host's templates, which is how consistency is achieved *without* the package knowing any CSS.

### 4.4 Registration functions

```python
declare(spec: SlotSpec) -> None       # only valid in slots.py discovery phase
contribute(c: Contribution) -> None   # only valid in ui.py discovery phase
```

Calling either outside the discovery phase (i.e. after freeze) raises `RegistryFrozenError`. The check is a single boolean on the builder.

### 4.5 Context objects

```python
@dataclass(frozen=True, slots=True)
class SlotContext:
    request: HttpRequest
    kwargs: Mapping[str, Any]      # exactly what the host passed
    template_context: Context      # parent DTL context (read-only by convention)
    def __getitem__(self, k): ...  # kwargs first, then template_context
```

`models` filter: matches if slot kwargs contain `object` (or the single kwarg declared first in `SlotSpec.context` named `object`) whose `_meta.label_lower` is in `models`. If a contribution sets `models` and the slot passes no `object`, it's **hidden** (reason `MODEL_MISMATCH`), never an error.

---

## 5. Lifecycle

```
Django setup → AppConfig.ready() of djslots
   Phase 1 DECLARE   : autodiscover_modules("slots")   → builder.slots
   Phase 2 DISCOVER  : autodiscover_modules("ui")      → builder.contributions
   Phase 3 VALIDATE  : (lazy, via django.core.checks; also run in strict ready for DEBUG)
   Phase 4 FREEZE    : build Snapshot; builder.close(); module global _snapshot = snap
```

### 5.1 Ordering requirement (a real gotcha)

`djslots` must be listed **before** apps whose `ui.py` it needs to discover? No. Discovery uses `autodiscover_modules`, which imports each installed app's module regardless of order, **but `djslots.apps.DjslotsConfig.ready()` runs in INSTALLED_APPS order relative to other apps' `ready()`**. Rule: **freeze in `ready()`, but only after the app registry is fully ready**, which is guaranteed inside any `ready()`, since all models are loaded by then. Other apps' `ready()` may still run later and are allowed to import things lazily; `ui.py` must therefore **not depend on another app's `ready()` side effects.** Document it; add a check that flags `ui.py` modules importing app registries at import time **[best-effort, advisory]**.

### 5.2 Dev autoreload

Under `runserver` autoreload, a changed `ui.py`/`slots.py` restarts the process → fresh registry. No in-process reload logic needed (consistent with decision 3: no runtime mutation).

### 5.3 Tests / reuse of the registry

`djslots.testing.override_snapshot(snapshot)` swaps the module global for the duration of a context manager; **this is the only sanctioned mutation point** and is excluded from prod (`if not settings.DEBUG and not _TESTING: raise`) to keep the "immutable in production" invariant honest.

---

## 6. Components in detail

### 6.1 Registry: Builder → Snapshot

```python
@dataclass(frozen=True, slots=True)
class Snapshot:
    slots: Mapping[str, SlotSpec]                     # includes alias → canonical map
    by_slot: Mapping[str, tuple[Contribution, ...]]   # pre-sorted by (weight, id)
    by_id: Mapping[str, Contribution]
    # Wrap mappings with types.MappingProxyType; values are tuples.
```

- Sorting happens **once**, at freeze: `sorted(key=lambda c: (c.weight, c.id))`.
- Alias resolution: `by_slot` is populated under **both** canonical and alias names (same tuple object) so the hot path needs **no** alias branch. Alias use is flagged at validate time (W020), not render time.
- Contributions whose slot is undeclared are **kept out of `by_slot`** and reported as E001; in non-strict prod boots, they're logged once and ignored (so a broken plugin can't prevent boot **only if** `STRICT` is False. In strict mode `check` fails).

### 6.2 Discovery

`autodiscover_modules` (Django built-in; same mechanism as `admin.autodiscover`). Import errors **propagate** (a plugin with a broken `ui.py` must be loud at boot, not silently absent). The one exception: `ModuleNotFoundError` *for the module itself* (app has no `ui.py`) is normal and ignored. Django's helper already handles this.

### 6.3 Template tags (`{% load djslots %}`)

| Tag | Purpose | Example |
|---|---|---|
| `{% slot "name" k=v ... %}` | Render all visible `TemplateContribution`/`CallableContribution` in the slot, concatenated in order | `{% slot "crm.customer.detail.sidebar" object=customer %}` |
| `{% slot_items "name" as items %}` | Return visible **data** contributions (`MenuItem`, `Action`) as a list for the host to loop over | `{% slot_items "crm.customer.detail.actions" object=customer as actions %}` |
| `{% slot_menu "name" as tree %}` | Return the menu **tree** (groups merged, empty groups pruned, active marked) | `{% slot_menu "crm.nav.main" as nav %}` |

Why three tags instead of one: **data vs rendered HTML is a type distinction** (decision 2). One polymorphic tag would force the host to guess what it receives.

Item objects returned to templates (`ResolvedItem`) expose: `label`, `url` (resolved), `icon`, `active`, `children`, `method`, `confirm`, `id`, `weight`, and, **in DEBUG only**, `.debug` (owner app, reasons). Immutable, built per request from the frozen contribution.

### 6.4 Visibility pipeline

Cheapest-first, short-circuiting:

1. **Model filter** (`models`): string-set membership.
2. **Permissions**: `request.user.has_perm(p)` for each p. (Anonymous with required perms → hidden; `has_perm` handles it.)
3. **Predicate** `visible(ctx)`.

Per-request memo (`request._djslots`, a `__slots__` object created lazily, **not** thread-local so async-safe) stores `visibility[contribution_id] → bool` **only for contributions without `models` and without a predicate that reads slot kwargs**. i.e. when the result can't depend on slot arguments. Otherwise memoizing would be wrong (a row-level slot gives different answers per object). Implementation: memoize permission results per `(user pk, perm)` rather than per contribution; keep it simple:

```python
perm_memo: dict[str, bool]   # perm string → bool for this request
```

Predicates are never memoized (they may depend on kwargs). **Trade-off accepted:** a predicate-heavy slot re-evaluates each render. Authors are told: keep predicates cheap and pure.

### 6.5 Failure isolation

```python
try:
    html = c.render(ctx)
except Exception as exc:
    if STRICT: raise
    logger.exception(...)                      # structured extras
    contribution_failed.send(sender=type(c), contribution=c, slot=name, exc=exc, request=request)
    html = DEBUG_ERROR_BOX if DEBUG else ""
```

`BaseException` (KeyboardInterrupt, SystemExit) is **not** caught. 

**Documented hard limit:** this cannot repair a broken PostgreSQL transaction. If a contribution's query fails inside an `atomic` block, the *next* query on that connection raises `TransactionManagementError`. Contract: contributions are **read-only**, and `context_fn` should not catch-and-continue around DB errors. The contract test (§11) asserts no writes during render. A savepoint-per-contribution mode is **not offered** in V1 (cost: DB round-trips per contribution).

### 6.6 Debug overlay

Gate: `settings.DEBUG and DJSLOTS["DEBUG_OVERLAY"]` **at import/ready time** → the tag function is bound to the debug or prod implementation once. In production the debug code path is *never executed and emits nothing*, not even a comment.

Mechanism (decision from parent D10-B): **HTML comments + a small JS overlay**, so there is no layout impact.

```html
<!--djslots:start name="crm.customer.detail.sidebar" visible=2 registered=3-->
 ...contributions, each wrapped in <!--djslots:c id="billing.balance" w=200 ms=0.8 q=0-->…<!--djslots:/c-->
<!--djslots:end-->
```

- The overlay JS (`static/djslots/overlay.js`, ~150 lines, no dependencies) uses a `TreeWalker` over comment nodes, computes bounding boxes from the sibling range between start/end markers, and draws absolutely-positioned outlines + labels. **Empty slots** still emit `start`/`end` back-to-back, so they can be drawn as a placeholder tag (this is the most valuable case for developers).
- Toggle: `?slots=1` sets a cookie; `?slots=0` clears it. The `<script>` is injected only if the cookie is set. Injection happens through the tag itself on the **first** slot rendered (no middleware, no response rewriting).
- **Known limitation:** boxes for slots inside `<tbody>`/`<ul>`/inline contexts depend on rendered siblings; when a range contains no element nodes (empty slot) the overlay draws a small badge at the marker's parent offset. Document as best-effort.
- **CSP:** the overlay is DEBUG-only; its inline bootstrap uses `request.csp_nonce` if present (Django ≥ 6.0 with the CSP context processor) else a `<script src>` to static. Prefer `src` always. **No inline JS at all.**

Inspector: `GET /__djslots__/` (URL included only when `DEBUG` is true via `djslots.urls`, which hosts include conditionally). Static table: slot → contributions → app, weight, perms, last render ms/queries (from a small per-process ring buffer, **DEBUG only**), and hidden reasons from the *current request cookie session* (best-effort).

Management commands:

- `manage.py list_slots [--unused] [--json]`
- `manage.py check_slots` (runs only the djslots checks; fast CI step)
- `manage.py export_slot_catalog [--format md|json] [--stable-only]`

### 6.7 N+1 guard (DEBUG)

The request-scoped counter increments per `{% slot %}` render by slot name. If a slot renders more than `MAX_SLOT_RENDERS_PER_REQUEST` times, log a **single** warning per (request, slot) naming the likely cause: "slot is inside a loop; use `slot_items` with data kinds." Zero cost in prod (debug-bound implementation).

---

## 7. Hot path & performance design

### 7.1 `{% slot %}` implementation outline

```python
def _slot_prod(context, name, **kwargs):
    contributions = _snapshot.by_slot.get(name)
    if not contributions:
        return ""                                  # empty/undeclared-at-runtime fast path
    request = context["request"]
    ctx = SlotContext(request, kwargs, context)
    out = []
    for c in contributions:
        if not _is_visible(c, ctx):               # cheap checks, §6.4
            continue
        out.append(_render_one(c, ctx))           # failure boundary, Strategy B
    return mark_safe("".join(out))
```

- `_snapshot` is a **module-level name** read directly (one global lookup). No function call to fetch it.
- `""` returns for empty slots: a `simple_tag` still goes through Django's tag machinery (`SimpleNode.render`); that overhead is Django's, and the baseline in the benchmark is exactly "an empty `{% simple_tag %}`", not an `{% if False %}`. **Correction to the parent doc's budget:** the empty slot cannot be indistinguishable from `{% if False %}` because a tag node must resolve its arguments. The honest target is "equal to any trivial `simple_tag`". Measure and publish.

### 7.2 Template contribution rendering (Strategy B, verified)

```python
tpl = get_template(c.template).template      # django.template.base.Template via cached loader
extra = c.context_fn(ctx) if c.context_fn else {}
extra["slot_ctx"] = ctx  # optional convenience; name reserved
with context.push(extra):                    # NEVER context.new(); NEVER render_to_string(request=...)
    html = tpl.render(context)
```

- **Always `get_template` at render time** (not stored in the snapshot). Under the cached loader it's a dict hit; in DEBUG (no cache) it preserves live template reload. Validated at startup (E003) either way.
- `context.push(extra)` pops automatically on exit, so contributions can't leak variables into the host template (verified in tests, §11).
- If `extra` contains a key shadowing a processor variable (e.g. `user`), the contribution's value wins *inside its own render only*. That's the correct, expected semantics.

### 7.3 Menu building (`slot_menu`)

At **freeze**: group structure, sorting, `url_name` → verified reversible (E004). **Reverse is not cached** (URL args may be request-dependent, and `reverse()` is fast); optionally cache *argument-free* reversals in a dict at freeze **only if the benchmark proves it matters**. Do not do it speculatively.

Per request: filter by permission (using `perm_memo`), prune empty groups, mark `active` via `request.resolver_match.view_name`/`url_name` + namespaces (**no re-resolving the path**), return an immutable tree. Complexity: O(visible items).

*Edge:* `request.resolver_match` is `None` in some contexts (error pages, test clients before resolve). Treat as "nothing active"; never raise.

### 7.4 What V1 will **not** optimize (YAGNI, on the record)

Fragment caching, filtered-menu caching, batch rendering, and URL-reverse caching all wait for benchmark evidence. Each is documented as a V1.x candidate with the metric that would trigger it.

### 7.5 Memory and thread-safety

Snapshot is deeply immutable (tuples, `MappingProxyType`, frozen dataclasses). No locks. All per-request state lives on `request`. Contributions must be stateless; the docs state this because the **cached template loader requires thread-safe tags**, and our tag holds no mutable state.

---

## 8. System checks

All registered under `djslots` tag; run by `manage.py check`.

| ID | Level | Condition |
|---|---|---|
| E001 | Error | Contribution targets undeclared slot (or alias not resolving) |
| E002 | Error | Duplicate contribution `id` |
| E003 | Error | `TemplateContribution.template` not found (`get_template`) |
| E004 | Error | `url_name` doesn't reverse (only when no `url_args` are required; else Warning W050) |
| E005 | Error | Contribution kind not allowed by `SlotSpec.kinds` |
| E006 | Error | `permissions` entry not in `app_label.codename` format |
| E007 | Error | Contribution `id` prefix ≠ an installed app label |
| E008 | Error | Duplicate slot declaration (same name, different spec) |
| E009 | Error | Template string contains `#` (partials not yet supported) |
| E010 | Error | `request` context processor missing |
| E011 | Error | `requires` > `API_VERSION` |
| E012 | Error | `before`/`after` set (reserved) |
| W020 | Warning | Contribution uses a deprecated alias or `DEPRECATED` slot |
| W040 | Warning | `max_contributions` exceeded |
| W050 | Warning | `url_name` has `url_args`; reversibility unchecked |
| W060 | Warning | Slot declared but no `{% slot %}`/`{% slot_items %}`/`{% slot_menu %}` usage found in templates (static scan; advisory) |

Notes:
- Unknown permission *codenames* are **not** checked in V1: permissions may not exist before migrations run → false positives. Documented as a conscious omission.
- `reverse()`-based checks tagged `Tags.urls`.
- W060's scanner: regex over templates found by the template loaders' `get_dirs()`/app dirs; **advisory only** (dynamic names `{% slot name %}` can't be scanned, so we only flag literal-string usages and never claim "unused" definitively).

---

## 9. Security rules (V1)

1. **Hiding ≠ authorizing.** First paragraph of the plugin guide: protect the *view* with `permission_required`; `permissions=` on contributions is presentation only.
2. Templates come from files only. No template-from-string, no DB templates (SSTI non-goal).
3. `CallableContribution.render` must return `SafeString`; in DEBUG a `str` return raises `TypeError`; in prod it is **escaped** (fail-safe) and logged.
4. `MenuItem`/`Action` labels are plain strings/lazy strings, always autoescaped by the host template. The package never calls `mark_safe` on label data. `Action.href` is validated: must start with `/` or `http(s)://`; `javascript:` and `data:` rejected (E013).
5. Debug overlay emits nothing when `DEBUG=False` (tested by output diff).
6. A plugin is **not sandboxed**: it executes arbitrary Python in your process. Stated in `SECURITY.md`.
7. **Inline handlers and inline scripts in contributions:** V1 ships no asset handling, so docs instruct plugin authors to avoid inline JS/handlers so hosts can enforce CSP. (Full nonce plumbing: V1.1.)

---

## 10. Observability

- Logger `djslots` (`logging.getLogger("djslots")`); structured `extra={slot, contribution_id, app, duration_ms}` on failures.
- Signal `contribution_failed(sender, contribution, slot, exc, request)`.
- No metrics dependency. Hosts connect the signal to Sentry/StatsD themselves. (OpenTelemetry integration: V1.x extra.)
- DEBUG-only per-contribution timing (`time.perf_counter()` ×2) and query counting via `connection.execute_wrapper`. **Not** active in prod.

---

## 11. Testing strategy and mandatory tests

### 11.1 Test utilities shipped in `djslots.testing`

| Utility | Purpose |
|---|---|
| `override_snapshot(snapshot)` | Swap registry in tests |
| `build_snapshot(slots=[...], contributions=[...])` | Construct a frozen snapshot declaratively |
| `render_slot(name, request=None, user=None, **kwargs) → str` | Render one slot without writing a template |
| `assert_contribution_contract(contribution, **ctx)` | Renders and asserts: no queries beyond a budget, no writes, `SafeString` output, no exception |
| `assert_no_lazy_queries(...)` | Uses Django **6.1+** `FETCH_RAISE` if available (`hasattr(models, "FETCH_RAISE")`), else falls back to `assertNumQueries` |

### 11.2 Mandatory regression tests (each corresponds to a decision or finding)

1. `test_context_processor_runs_once`: counting processor + 50 contributions → exactly 1 call. (§1.1)
2. `test_context_new_regression`: documents *why* B ≠ C: a contribution using `request` renders correctly. (§1.1)
3. `test_push_does_not_leak`: variables from `context_fn` aren't visible after the slot.
4. `test_frozen_snapshot_immutable`: mutation attempts raise.
5. `test_register_after_freeze_raises`.
6. `test_ordering_deterministic`: property-based (`hypothesis`): arbitrary weights/ids → stable, total order.
7. `test_alias_resolves_and_warns`.
8. `test_empty_slot_zero_queries`, `test_populated_slot_zero_framework_queries`.
9. `test_strict_modes`: STRICT True re-raises; False logs, emits signal, renders "" (prod) / error box (DEBUG).
10. `test_debug_off_emits_nothing`: byte-for-byte equality of output with overlay code present vs a build without it.
11. `test_menu_active_and_pruning`.
12. `test_resolver_match_none_safe`.
13. `test_models_filter_hidden_not_error`.
14. `test_href_scheme_validation`.
15. `test_partial_syntax_rejected_in_v1`.
16. `test_postgres_failed_query_in_atomic` (**documents** the transaction-poisoning behaviour as a known limit; marked `xfail`/informational, runs only if PostgreSQL is configured in CI).

### 11.3 Matrix and quality gates

- `nox` sessions × GitHub Actions: Django **{5.2, 6.0, 6.1}** × Python **{3.12, 3.13, 3.14}** (+ `6.2` allow-failure job once RC exists).
- SQLite for the suite; **one PostgreSQL job** for test 16 and transaction behaviour.
- `ruff` (lint+format), `mypy --strict` on `src/` with `django-stubs` (small `# type: ignore` budget, tracked in CI output).
- Coverage ≥ 90% overall; **100% branch coverage for `registry.py` and `visibility.py`** (small, critical files).
- `pip-audit` on dev + runtime deps.

---

## 12. Benchmarks (milestone M3, but scaffold from M0)

Scenarios (each run under cached loader, `DEBUG=False`):

| ID | Scenario | Baselines compared |
|---|---|---|
| B1 | 1 page, 0 contributions in the slot | empty `simple_tag` |
| B2 | 1 page, 1/10/50 template contributions | hand-written `{% include %}` ×N |
| B3 | Same, with 5 permission checks each | hand-written `{% if perms.x %}` |
| B4 | 200-row table with a data-kind slot via `slot_items` once vs slot-per-row | each other |
| B5 | Menu with 100 items, 10 groups | static hand-written `<ul>` |
| B6 | Startup: freeze with 1,000 contributions | n/a |

Reporting: **relative overhead vs baseline**, plus absolute µs/page; machine, Python and Django versions recorded. Use `pytest-benchmark`; CI compares **within the same job run** (baseline and candidate measured back-to-back) to tolerate noisy shared runners; threshold chosen empirically after observing variance (**do not pick a number in advance**). Publish the results page including any **unflattering numbers**.

---

## 13. Repository layout (V1)

```
djslots/
├─ pyproject.toml
├─ README.md                      # pitch, 5-min quickstart, "when NOT to use this" (parent §16)
├─ SECURITY.md  CONTRIBUTING.md  CODE_OF_CONDUCT.md  CHANGELOG.md  LICENSE
├─ noxfile.py
├─ src/djslots/
│  ├─ __init__.py                 # public API only; __all__ explicit
│  ├─ apps.py                     # AppConfig.ready: discover + freeze
│  ├─ conf.py                     # settings → constants
│  ├─ declarations.py             # SlotSpec, Stability
│  ├─ contributions.py            # kinds
│  ├─ registry.py                 # Builder, Snapshot, freeze
│  ├─ discovery.py
│  ├─ checks.py
│  ├─ visibility.py
│  ├─ render.py                   # Strategy B, failure boundary
│  ├─ menus.py                    # tree build, active marking
│  ├─ signals.py
│  ├─ testing.py
│  ├─ urls.py                     # inspector (DEBUG)
│  ├─ views.py
│  ├─ templatetags/djslots.py
│  ├─ static/djslots/overlay.js
│  ├─ templates/djslots/inspector.html
│  ├─ management/commands/{list_slots,check_slots,export_slot_catalog}.py
│  └─ py.typed
├─ example_project/               # mini ISP CRM: core + 3 plugin apps (billing, tickets, monitoring)
├─ benchmarks/
├─ tests/
└─ docs/                          # MkDocs Material, Diátaxis; includes adr/ split from the parent doc
```

`pyproject.toml`: PEP 621 metadata, `requires-python = ">=3.12"`, `dependencies = ["Django>=5.2"]`, classifiers for Django 5.2/6.0/6.1, `hatchling` build backend, `py.typed` included.

---

## 14. Example project (the portfolio piece)

A deliberately small ISP-CRM host (`crm_core`) declaring slots such as:

| Slot | Kinds | Used for |
|---|---|---|
| `crm.nav.main` | MenuItem, MenuGroup | Sidebar navigation |
| `crm.page.header.actions` | Action | Page-level buttons |
| `crm.customer.detail.sidebar` | TemplateContribution, CallableContribution | Customer panels |
| `crm.customer.detail.actions` | Action | Per-customer buttons |
| `crm.customer.list.row_actions` | Action | **Row-level; data kind only** (§6.7) |
| `crm.dashboard.widgets` | TemplateContribution | Dashboard cards |

Three plugin apps, each *independent* (installing or removing it requires **only** an `INSTALLED_APPS` change):

1. **`billing`**: nav item + customer balance panel + "Create invoice" action (permission-gated).
2. **`tickets`**: nav group with 2 items + customer ticket panel + dashboard widget.
3. **`monitoring`**: dashboard widget + a **deliberately broken** contribution behind a settings flag, so the demo can *show* failure isolation and the debug overlay's error box.

Include a 60-second screen recording of: install plugin → UI changes → overlay on → inspector → broken plugin isolated.

---

## 15. Documentation deliverables

| Doc | Content |
|---|---|
| **Quickstart** | 5 minutes: declare one slot, contribute one item |
| **Plugin author guide** | Contracts: read-only, stateless, cheap predicates, no inline JS, `id` prefixing, weight convention (core 0–99, first-party 100–499, third-party 500+) |
| **Host guide** | Declaring slots, naming, stability, deprecation via `aliases`, rendering data kinds in your own templates |
| **Reference** | API, settings, checks table, management commands |
| **Explanation** | Why slots, why frozen, why Strategy B (with the §1.1 experiment reproduced as a runnable script) |
| **ADRs** | Parent decision record split into `NNNN-title.md` |
| **Benchmarks** | Published results + methodology |
| **When NOT to use** | Parent §16 alternatives |

---

## 16. Milestones (V1)

| M | Deliverable | Exit criterion |
|---|---|---|
| **M0** (≈3 days) | Registry + `{% slot %}` + `TemplateContribution` + the §1.1 experiment as a test + B1/B2 benchmark | A published number: overhead vs hand-written includes |
| **M1** (≈1 wk) | Declarations, discovery, freeze, all kinds, visibility pipeline, checks E001–E013, `list_slots` | Example project runs with 2 plugins; A1, A3, A5 pass |
| **M2** (≈1 wk) | Failure isolation, signals, `slot_items`, `slot_menu`, N+1 guard | A4 passes; menu tests green |
| **M3** (≈1 wk) | Debug overlay (comments+JS), inspector, `export_slot_catalog`, `testing.py` | A6, A7 pass |
| **M4** (≈1 wk) | Benchmark suite B1–B6, CI matrix, typing, docs site | A8, A9 pass |
| **M5** (≈1 wk) | Third plugin, outside-reviewer test of the guide, security pass, 0.9 → 1.0-rc | A10 passes; API review |

**Do not tag 1.0 until an external person has written a plugin from the docs alone.** Ship `0.x` first.

---

## 17. Risks specific to V1

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| API shape wrong (slot context, `models` semantics, `MenuItem` fields) | High | High (public contract) | 0.x releases; reserve `before`/`after`; keep kinds as frozen dataclasses so fields can be *added* with defaults without breaking |
| Overlay JS fragile across layouts | Medium | Low (dev tool) | Best-effort contract; keep the wrapper-div fallback toggle as a documented option (post-V1 if requested) |
| Matrix cost (3 Django × 3 Python) | Certain | Medium | `nox` + cache; drop 6.0 once 6.2 LTS ships (6.0 security support ends April 2027) |
| Benchmarks reveal framework overhead is larger than hoped | Medium | Medium | M0 spike exists to learn this **first**; publish honestly |
| Scope creep from "just one more slot kind" | High | High | Non-goals list is binding; new kinds need an ADR |
| Naming conflict / confusion with component "slots" | Medium | Low | Check names pre-publish; docs glossary: "slot (extension point) ≠ slot (component fill)" |
| Python 3.12+ floor excludes some 5.2 users | Low | Low | Documented; revisit on demand |

---

## 18. Open questions to resolve during M0-M1 (do not guess; test)

1. Does `autodiscover_modules("slots")` before `"ui"` behave correctly when an app's `ui.py` imports from another app's `slots.py` (import-order edge cases)?
2. `ModelBackend` permission-cache behaviour for repeated `has_perm` (confirm; drop `perm_memo` if redundant: less code is better).
3. Exact `SimpleNode` overhead on an empty slot vs a no-op custom node. If significant, consider a hand-rolled `Node` subclass (`template.Node`) instead of `simple_tag` for `{% slot %}` and measure the benefit before adopting.
4. Overlay behaviour inside `<table>` contexts across browsers. Prototype before promising.
5. Whether the `models` filter should use `ContentType`-style labels or `_meta.label_lower` only (current choice: label_lower: no DB hit).

---

## Appendix: Reproducing the §1.1 experiment

The experiment lives in the repo as `tests/test_context_processor_runs_once.py` and `benchmarks/strategy_comparison.py`. Core idea (≈40 lines): configure DTL with the cached locmem loader and a counting context processor, register a `simple_tag(takes_context=True)` that renders `contrib.html` under three strategies (A: `render_to_string(request=...)`, B: `push`, C: `new`), render a page with N contributions, and assert the counts (A = N+1, B = 1, C = 1 but `request` missing). Include it in the *Explanation* docs: it is the most convincing single artifact in the project.
