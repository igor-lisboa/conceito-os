import datetime as dt
import uuid

from django import forms
from django.contrib import messages
from django.shortcuts import redirect
from django.urls import reverse
from django.utils.translation import gettext
from django.utils.translation import gettext_lazy as _
from django.views.generic import FormView, TemplateView

from apps.accounts.mixins import CapabilityRequiredMixin
from apps.accounts.permissions import Capability
from apps.clients.queries import visible_clients
from apps.core.choices import translated_choices
from apps.core.timezones import company_today

from .models import EXPECTED_METRICS, Metric, MetricEntry, Platform

# MetricEntry.source values; only "manual" exists until a network API is connected (TD-19).
SOURCE_LABELS = {"manual": _("Manual entry")}


def _parse_month(text):
    """Accept YYYY-MM and return the first day of that month, or None."""
    try:
        year, month = (int(part) for part in text.split("-"))
        return dt.date(year, month, 1)
    except (ValueError, AttributeError):
        return None


class MetricEntryForm(forms.Form):
    client = forms.ModelChoiceField(label=_("Client"), queryset=None, empty_label=_("Choose a client"))
    platform = forms.ChoiceField(label=_("Network"), choices=translated_choices(Platform))
    metric = forms.ChoiceField(label=_("Metric"), choices=translated_choices(Metric))
    month = forms.CharField(label=_("Month"), help_text=_("Format: YYYY-MM"), max_length=7)
    value = forms.IntegerField(label=_("Value"), min_value=0)

    def __init__(self, *args, membership, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["client"].queryset = visible_clients(membership)

    def clean_month(self):
        month = _parse_month(self.cleaned_data["month"])
        if month is None:
            raise forms.ValidationError(_("Use the format YYYY-MM, for example 2026-10."))
        return month


class ReportView(CapabilityRequiredMixin, TemplateView):
    """Monthly report for one client: every expected metric, or N/D when nobody entered it.

    Filter first (D-156 answer 7B): nothing is shown until the person submits the form with a client. The client is
    required; the month defaults to the current month once a client is chosen (Claude's call, 2026-12-28).
    """

    required_capability = Capability.READ_REPORTS
    template_name = "reports/report.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        membership = self.request.membership
        clients = visible_clients(membership)
        # The form always sends its "client" field, so its presence means the person pressed Show.
        submitted = "client" in self.request.GET
        try:
            chosen = uuid.UUID(self.request.GET.get("client", ""))
        except ValueError:
            chosen = None
        client = clients.filter(pk=chosen).first() if chosen else None
        month = None
        if client is not None:
            month = _parse_month(self.request.GET.get("month", "")) or company_today(membership.organization).replace(
                day=1
            )

        rows = []
        if client is not None:
            # MET-002: each value shows its source and when it was entered. Missing values show N/D.
            entries = {
                (entry.platform, entry.metric): entry
                for entry in MetricEntry.objects.filter(client=client, month=month)
            }
            for platform, metrics in EXPECTED_METRICS.items():
                for metric in metrics:
                    entry = entries.get((platform, metric.value))
                    rows.append(
                        {
                            "platform": Platform(platform).label,
                            "metric": gettext(metric.label),
                            "value": entry.value if entry else "N/D",
                            "source": SOURCE_LABELS.get(entry.source, entry.source) if entry else "N/D",
                            "entered": entry.updated_at.date() if entry else "N/D",
                            "missing": entry is None,
                        }
                    )

        context.update(
            {
                "clients": clients,
                "client": client,
                "month": month,
                "submitted": submitted,
                "client_error": submitted and client is None,
                "rows": rows,
                "can_enter": self.request.membership.role in ("owner", "account_manager", "creative"),
            }
        )
        return context


class MetricEntryView(CapabilityRequiredMixin, FormView):
    required_capability = Capability.ENTER_METRICS
    template_name = "reports/entry_form.html"
    form_class = MetricEntryForm

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["membership"] = self.request.membership
        return kwargs

    def get_initial(self):
        asked = {name: self.request.GET[name] for name in ("client", "month") if name in self.request.GET}
        return {**super().get_initial(), **asked}

    def form_valid(self, form):
        data = form.cleaned_data
        entry, created = MetricEntry.objects.update_or_create(
            client=data["client"],
            platform=data["platform"],
            metric=data["metric"],
            month=data["month"],
            defaults={
                "organization": self.request.membership.organization,
                "value": data["value"],
                "created_by": self.request.user,
            },
        )
        messages.success(self.request, gettext("Value saved.") if created else gettext("Value updated."))
        return redirect(
            f"{reverse('report')}?client={entry.client_id}&month={entry.month:%Y-%m}"
        )
