from django import forms
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from apps.accounts.models import Membership
from apps.accounts.permissions import Capability, has_capability
from apps.clients.queries import visible_clients
from apps.core.choices import translated_choices
from apps.core.currency import company_currencies
from apps.core.timezones import company_today

from .models import Lead, LeadFit, LeadSource, LeadStage, Proposal, ProposalStatus


class _OwnerChoice(forms.ModelChoiceField):
    def label_from_instance(self, obj):
        return obj.user.get_full_name() or obj.user.email


class LeadForm(forms.ModelForm):
    source = forms.ChoiceField(label=_("Source"), choices=translated_choices(LeadSource))
    stage = forms.ChoiceField(
        label=_("Stage"), choices=translated_choices(LeadStage), initial=LeadStage.TO_CONTACT.value
    )
    opted_out = forms.BooleanField(required=False, label=_("Opted out (no new contact)"))
    fit = forms.ChoiceField(label=_("Fit assessment"), choices=translated_choices(LeadFit))
    owner = _OwnerChoice(label=_("Owner"), queryset=None, empty_label=_("Choose a person"))

    class Meta:
        model = Lead
        fields = [
            "name", "source", "stage", "contact", "next_action", "next_action_date", "notes",
            "lookup_date", "fit", "owner", "rationale",
        ]
        labels = {
            "name": _("Name"),
            "contact": _("Contact"),
            "next_action": _("Next action"),
            "next_action_date": _("Next action date"),
            "notes": _("Notes"),
            "lookup_date": _("Lookup date"),
            "rationale": _("Rationale"),
        }
        widgets = {
            "next_action_date": forms.DateInput(attrs={"type": "date"}),
            "lookup_date": forms.DateInput(attrs={"type": "date"}),
            "rationale": forms.Textarea(attrs={"rows": 3}),
            "notes": forms.Textarea(attrs={"rows": 3}),
        }

    def __init__(self, *args, membership, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["opted_out"].initial = self.instance.opted_out
        organization = membership.organization
        # D-123, option 2A: the owner is one person who can see the CRM (D-16).
        people = [
            m.pk for m in Membership.objects.filter(organization=organization).select_related("user")
            if has_capability(m, Capability.MANAGE_CRM)
        ]
        self.fields["owner"].queryset = Membership.objects.filter(pk__in=people).select_related("user")
        if self.instance._state.adding:
            # New leads start with today's date and the person who is adding them (D-123, 3A).
            self.initial["lookup_date"] = company_today(organization)
            self.initial["owner"] = membership.pk
        if not self.instance.fit:
            # Nothing is assessed until a person chooses it: no value is suggested, on an old lead without one either.
            self.fields["fit"].choices = [("", _("Choose the fit")), *self.fields["fit"].choices]

    def save(self, commit=True):
        """The checkbox records the time of the opt-out, and keeps the first time if it was already set."""
        lead = super().save(commit=False)
        if self.cleaned_data.get("opted_out"):
            lead.opted_out_at = lead.opted_out_at or timezone.now()
        else:
            lead.opted_out_at = None
        if commit:
            lead.save()
        return lead


class ProposalForm(forms.ModelForm):
    status = forms.ChoiceField(label=_("Status"), choices=translated_choices(ProposalStatus))
    lead = forms.ModelChoiceField(label=_("Lead"), queryset=None, required=False, empty_label=_("No lead"))
    client = forms.ModelChoiceField(label=_("Client"), queryset=None, required=False, empty_label=_("No client"))

    class Meta:
        model = Proposal
        fields = ["title", "amount", "currency", "status", "lead", "client"]
        labels = {"title": _("Title"), "amount": _("Amount"), "currency": _("Currency")}

    def __init__(self, *args, membership, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["lead"].queryset = Lead.objects.filter(organization=membership.organization)
        self.fields["client"].queryset = visible_clients(membership)
        # The company's currencies, starting in the first one, as on a finance entry.
        currencies = company_currencies(membership.organization)
        self.fields["currency"] = forms.ChoiceField(
            label=_("Currency"), required=False, choices=currencies, initial=currencies[0][0])

    def clean_currency(self):
        return self.cleaned_data["currency"] or self.fields["currency"].initial
