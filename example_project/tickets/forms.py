"""Django ModelForm and FormSet examples for djslots integration."""

from __future__ import annotations

from typing import ClassVar

from django import forms

from tickets.models import SupportTicket


class QuickTicketForm(forms.ModelForm):
    """Plugin-owned ModelForm rendered inside a djslots sidebar slot."""

    class Meta:
        model = SupportTicket
        fields = ("subject", "priority")
        widgets: ClassVar[dict[str, forms.Widget]] = {
            "subject": forms.TextInput(attrs={"placeholder": "Describe issue..."}),
            "priority": forms.Select(
                choices=[
                    ("Low", "Low"),
                    ("Normal", "Normal"),
                    ("High", "High"),
                    ("Critical", "Critical"),
                ]
            ),
        }

    class Media:
        js = ("crm_core/js/form_helper.js",)


class QuickTagForm(forms.Form):
    """Simple form used to verify formset_factory inside djslots."""

    tag = forms.CharField(max_length=32)


QuickTagFormSet = forms.formset_factory(QuickTagForm, extra=1)
