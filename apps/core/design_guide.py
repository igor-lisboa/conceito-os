"""The design guide: every token and shared component as the product shows it (DSG-006, DSG-022).

For the platform administrator only: it is a working page of who designs the product, not of an agency.
"""

from django import forms
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.utils.translation import gettext_lazy as _
from django.views.generic import TemplateView

from .design_tokens import DARK, LIGHT, TEXT_PAIRS, colours, contrast, tokens

SAMPLE_CHOICES = [("one", _("First option")), ("two", _("Second option"))]


class SampleForm(forms.Form):
    empty = forms.CharField(label=_("Empty field"), help_text=_("The help text sits under the field."))
    filled = forms.CharField(label=_("Filled field"))
    wrong = forms.CharField(label=_("Field with an error"))
    locked = forms.CharField(label=_("Field that cannot change"), disabled=True, initial="MídiaOS")
    chosen = forms.ChoiceField(label=_("Choices"), choices=SAMPLE_CHOICES, widget=forms.RadioSelect)


def sample_form():
    """A form in the four states of a field. Nothing is ever sent."""
    form = SampleForm(data={"empty": "-", "filled": _("What the person wrote"), "wrong": "", "chosen": "one"},
                      auto_id="sample_%s")
    form.full_clean()
    form.data = {**form.data, "empty": ""}
    return form


class DesignGuideView(LoginRequiredMixin, TemplateView):
    template_name = "core/design_guide.html"

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated and not request.user.is_superuser:
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        light, dark, every = colours(LIGHT), colours(DARK), tokens(LIGHT)

        def group(prefix):
            return [(name, value) for name, value in every.items() if name.startswith(prefix)]

        return super().get_context_data(
            light=light, dark=dark, form=sample_form(), type_sizes=group("text-"),
            measures=group("space-") + group("radius") + group("shadow"),
            stages=[name for name, _value in group("status-")],
            pairs=[(text, surface, contrast(light[text], light[surface]), contrast(dark[text], dark[surface]))
                   for text, surface in TEXT_PAIRS],
            **kwargs)
