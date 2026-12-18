from django import forms
from django.utils.translation import gettext_lazy as _


class LinkDecisionForm(forms.Form):
    """A decision through an approval link: the typed name is required (POR-016, DLV-043)."""

    decision = forms.ChoiceField(choices=[("approve", _("Approve")), ("request_changes", _("Request changes"))])
    comment = forms.CharField(required=False, widget=forms.Textarea(attrs={"rows": 3}))
    typed_name = forms.CharField(label=_("Your name"), max_length=160)


class ClientDecisionForm(forms.Form):
    APPROVE = "approve"
    REQUEST_CHANGES = "request_changes"

    decision = forms.ChoiceField(
        label=_("Decision"),
        choices=[(APPROVE, _("Approve")), (REQUEST_CHANGES, _("Request changes"))],
        widget=forms.RadioSelect,
    )
    comment = forms.CharField(
        label=_("Comment (required when requesting changes)"),
        widget=forms.Textarea(attrs={"rows": 3}),
        required=False,
    )
