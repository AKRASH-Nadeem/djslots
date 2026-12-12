# Django forms, messages, pagination, and UI utilities

`djslots` renders contributions through Django's Strategy B `Context.push()` on top of the active `RequestContext`. As a result, Django's built-in frontend utilities—`ModelForm`, `Form`, `FormSet`, `form.media`, `{% csrf_token %}`, `django.contrib.messages`, `Paginator`, `humanize`, and `i18n`—work inside slot contributions across Django `5.2`, `6.0`, and `6.1`.

## How Django utilities flow through `djslots`

```mermaid
flowchart LR
    View["Host View<br/>(RequestContext: request, csrf_token, messages, user)"] --> Tag["{% slot 'crm.customer.detail.sidebar' object=customer %}"]
    Tag --> CtxFn["Plugin context_fn(ctx)<br/>Instantiates ModelForm / Paginator / FormSet"]
    CtxFn --> Push["Strategy B: template_context.push(...)<br/>Inherits csrf_token, messages, static, i18n"]
    Push --> Render["Plugin Template<br/>{% csrf_token %}, {{ form.as_div }}, {{ form.media }}, {{ page_obj }}"]
    Render --> Post["Plugin POST View<br/>Validates form, saves, messages.success(), redirects or HX-Trigger"]
```

## When to use what

| Scenario | Recommended pattern | Why |
|---|---|---|
| Plugin adds a **standalone create/edit form** in a sidebar or panel | Unbound `ModelForm` in `context_fn`, `{% csrf_token %}` + `{{ form.as_div }}`, `action` → plugin view | Zero host coupling; `Context.push()` inherits `csrf_token`; plugin view owns validation and `messages` |
| Form uses **Widgets with JS/CSS (`Media`)** | `{{ form.media }}` inside the contribution template, **or** `crm.page.assets` (`AGGREGATE`) when shared across plugins | `crm.page.assets` deduplicates `<script>`/`<link>` tags if multiple slots share a widget library |
| Plugin renders a **FormSet** | `formset_factory` in `context_fn`, `{{ formset.management_form }}{{ formset.as_div }}` | Standard Django management form and prefix isolation work unchanged |
| Plugin needs **extra `<input>` fields inside a host `<form>`** | Slot for rendering UI + **Python form-extension hook** (host calls `PluginForm(request.POST, prefix=...)`) | `djslots` renders HTML only; a host `ModelForm` will not validate or save unknown fields without a Python hook |
| Plugin emits **flash feedback after POST** | `django.contrib.messages` + a banner contribution in `crm.page.banners` | Decouples feedback banners from host templates using `visible=lambda ctx: bool(get_messages(ctx.request))` |
| Plugin displays **paginated lists** | `Paginator` in `context_fn` or lazy HTMX endpoint (`?tpage=`) | HTMX pagination (`hx-get` + `hx-target`) updates the slot without reloading the host page |
| Formatting & localization | `{% load humanize i18n l10n %}` in contribution templates | Standard DTL tag libraries work identically inside `Context.push()` |
| Template fragment caching (`{% cache %}`) | Cache **data** inside `context_fn` (keyed by user/perms/flags), **not** `{% cache %}` around `{% slot %}` | Wrapping `{% slot %}` in `{% cache %}` leaks per-user, per-permission, or A/B HTML across users |

## Standalone `ModelForm`, `form.media`, and `{% csrf_token %}`

Instantiate the unbound form in `context_fn(ctx)` and post to a permission-protected view in the plugin app:

```python
# tickets/forms.py
from django import forms
from tickets.models import SupportTicket

class QuickTicketForm(forms.ModelForm):
    class Meta:
        model = SupportTicket
        fields = ("subject", "priority")

    class Media:
        js = ("crm_core/js/form_helper.js",)
```

```python
# tickets/ui.py
from django.urls import reverse
from djslots import Contribution, contribute
from tickets.forms import QuickTicketForm

contribute(
    Contribution(
        id="tickets.quick_ticket_form",
        slot="crm.customer.detail.sidebar",
        template="tickets/partials/quick_ticket_form.html",
        permissions=("tickets.add_supportticket",),
        models=("crm_core.customer",),
        context_fn=lambda ctx: {
            "form": QuickTicketForm(),
            "action_url": reverse("tickets:quick_create", args=[ctx["object"].pk]),
        },
        weight=210,
    )
)
```

```django
{# tickets/templates/tickets/partials/quick_ticket_form.html #}
<div class="card">
  <h3>Quick Ticket (Django ModelForm)</h3>
  <form method="post" action="{{ action_url }}">
    {% csrf_token %}
    {{ form.as_div }}
    <button type="submit" class="btn">Create Ticket</button>
  </form>
  {{ form.media }}
</div>
```

## `django.contrib.messages` banner slot

Render Django's flash messages through a slot so any plugin can emit `messages.success(...)` or `messages.error(...)` without editing the host layout:

```python
# crm_core/ui.py
from django.contrib.messages import get_messages
from djslots import Contribution, contribute

contribute(
    Contribution(
        id="crm_core.messages_banner",
        slot="crm.page.banners",
        template="crm_core/partials/messages_banner.html",
        visible=lambda ctx: bool(get_messages(ctx.request)),
        weight=5,
    )
)
```

```django
{# crm_core/templates/crm_core/partials/messages_banner.html #}
{% for message in messages %}
<div class="card">
  <strong>{{ message.tags|default:"info"|title }}</strong>: {{ message }}
</div>
{% endfor %}
```

## HTMX-powered `Paginator` inside a slot

Combine `django.core.paginator.Paginator` in a lazy fragment view with `hx-get` pagination links so paging never reloads the host page:

```python
# tickets/views.py
from django.contrib.auth.decorators import permission_required
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, render
from django.views.decorators.vary import vary_on_headers

@permission_required("tickets.view_supportticket", raise_exception=True)
@vary_on_headers("HX-Request")
def customer_panel_partial(request, pk):
    customer = get_object_or_404(Customer, pk=pk)
    qs = SupportTicket.objects.filter(customer=customer, is_open=True).order_by("-id")
    page_obj = Paginator(qs, 2).get_page(request.GET.get("tpage", 1))
    return render(
        request,
        "tickets/customer_panel.html",
        {"customer": customer, "tickets": page_obj.object_list, "page_obj": page_obj},
    )
```

![Customer detail showing django.contrib.messages banner, Paginator-backed Recent Tickets card, and Quick Ticket ModelForm](../assets/demo-django-forms-paginator.png)

## `FormSet`, `humanize`, `i18n`, and caching caveats

- **FormSets:** Pass `QuickTagFormSet()` via `context_fn(ctx)` and render `{{ formset.management_form }}{{ formset.as_div }}`.
- **`humanize` & `i18n`:** Load `{% load humanize i18n l10n %}` directly in any contribution template (for example, `{{ open_count|intcomma }}` and `{% trans "Open Support Tickets" %}`).
- **`{% cache %}` warning:** Do **not** wrap `{% slot %}` in Django's `{% cache %}` template tag when contributions depend on `permissions=`, `feature=`, or `visible=`. Cache expensive query data inside `context_fn(ctx)` instead, keyed by user/permission/flag state.
