"""The paid boosts ledger pages (DLV-076; BST-001, BST-006, BST-010, BST-012; D-79).

The owner and account managers only (MANAGE_BOOSTS, BST-009). The rules live in the services.
"""

from datetime import date

from django.http import Http404
from django.shortcuts import redirect
from django.urls import reverse
from django.utils.translation import gettext_lazy as _
from django.views import View
from django.views.generic import FormView, TemplateView

from apps.accounts.mixins import CapabilityRequiredMixin
from apps.accounts.permissions import Capability
from apps.core.breadcrumbs import crumbs
from apps.core.currency import format_money
from apps.core.exceptions import NotFound
from apps.core.http import run_action
from apps.core.pagination import LIST_PAGE_SIZE, paged
from apps.core.timezones import company_today
from apps.tasks.queries import visible_tasks

from . import services
from .forms import BoostFilterForm, BoostForm
from .metrics import totals


def _month_param(text, today):
    try:
        year, month = (int(part) for part in (text or "").split("-"))
        if not 1 <= month <= 12:
            raise ValueError
        return year, month
    except ValueError:
        return today.year, today.month


def _month_key(year, month):
    return f"{year:04d}-{month:02d}"


def _shift(year, month, delta):
    index = year * 12 + (month - 1) + delta
    return index // 12, index % 12 + 1


def _money_or_nd(amount, code):
    return "N/D" if amount is None else format_money(amount, code)


def _money_lines(by_currency):
    """One line per currency, never added together (D-130). N/D when there is no value."""
    return [format_money(value, code) for code, value in sorted(by_currency.items())] or ["N/D"]


def _count_or_nd(value):
    return "N/D" if value is None else str(value)


class _BoostMixin(CapabilityRequiredMixin):
    required_capability = Capability.MANAGE_BOOSTS

    def dispatch(self, request, *args, **kwargs):
        # A scope miss (another client's boost, or a missing one) is a 404, after the capability check (BST-009).
        try:
            return super().dispatch(request, *args, **kwargs)
        except NotFound:
            raise Http404("Not found.") from None


class BoostListView(_BoostMixin, TemplateView):
    template_name = "boosts/list.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        membership = self.request.membership
        today = company_today(membership.organization)
        year, month = _month_param(self.request.GET.get("month"), today)
        client_pk = self.request.GET.get("client") or ""
        boosts = services.list_boosts(membership, year, month, client_pk or None)
        rows = [
            {
                "boost": boost,
                "date": boost.date,
                "client": boost.client.name,
                "metric": boost.get_metric_display(),
                "budget": _money_or_nd(boost.budget, boost.budget_currency),
                "spent": _money_or_nd(boost.spent, boost.spent_currency),
                "new_results": _count_or_nd(boost.new_results),
                "cost_per_result": _money_or_nd(boost.cost_per_result, boost.spent_currency),
                "status": boost.get_status_display(),
                "phase": boost.get_phase_display() if boost.phase else "—",
                "result": boost.get_result_display() if boost.result else "—",
            }
            for boost in boosts
        ]
        figures = totals(boosts)
        previous = _shift(year, month, -1)
        following = _shift(year, month, 1)
        context.update({
            "month_first": date(year, month, 1),
            "month_key": _month_key(year, month),
            "previous_month": _month_key(*previous),
            "next_month": _month_key(*following),
            "client_pk": client_pk,
            "filters": BoostFilterForm(
                {"month": _month_key(year, month), "client": client_pk}, clients=services.boost_clients(membership)
            ),
            "clear_url": f"?month={_month_key(year, month)}",
            # Totals above come from every boost of the month; only the table is paged (Igor, 2026-12-28).
            "rows": paged(self.request, rows, "page", LIST_PAGE_SIZE),
            "totals": {
                "budget": _money_lines(figures["budget"]),
                "budget_missing": figures["budget_missing"],
                "spent": _money_lines(figures["spent"]),
                "spent_missing": figures["spent_missing"],
                "new_results": _count_or_nd(figures["new_results"]),
                "new_results_missing": figures["new_results_missing"],
                "cost_per_result": _money_lines(figures["cost_per_result"]),
            },
        })
        return context


class _BoostFormView(_BoostMixin, FormView):
    form_class = BoostForm
    template_name = "boosts/form.html"
    current = None

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        membership = self.request.membership
        clients = list(services.boost_clients(membership))
        if self.current is not None and self.current.client.archived_at is not None:
            clients.append(self.current.client)
        kwargs["client_choices"] = clients
        return kwargs

    def get_context_data(self, **kwargs):
        return super().get_context_data(is_new=self.current is None, boost=self.current, **kwargs)

    def get_success_url(self):
        return f"{reverse('boosts_list')}?month={_month_key(self.saved_date.year, self.saved_date.month)}"

    def form_valid(self, form):
        data = form.cleaned_data
        values = {
            "date": data["date"],
            "client_pk": data["client_pk"],
            "theme": data.get("theme"),
            "content_link": data.get("content_link"),
            "audience": data.get("audience"),
            "metric": data["metric"],
            "budget": data.get("budget"),
            "budget_currency": data.get("budget_currency"),
            "duration_days": data.get("duration_days"),
            "before": data.get("before"),
            "after": data.get("after"),
            "spent": data.get("spent"),
            "spent_currency": data.get("spent_currency"),
            "status": data.get("status"),
            "phase": data.get("phase"),
            "result": data.get("result"),
        }
        saved = run_action(self.request, lambda: self._save(values), self.success_message)
        if not saved:
            return self.form_invalid(form)
        self.saved_date = data["date"]
        return redirect(self.get_success_url())


class BoostCreateView(_BoostFormView):
    success_message = _("Boost saved.")

    def get_context_data(self, **kwargs):
        trail = crumbs((_("Boosts"), reverse("boosts_list")), (_("New boost"), None))
        return super().get_context_data(breadcrumbs=trail, **kwargs)

    def get_initial(self):
        return {**super().get_initial(), "client_pk": self.request.GET.get("client", "")}

    def _save(self, values):
        return services.create_boost(self.request.membership, **values)


class BoostUpdateView(_BoostFormView):
    success_message = _("Boost saved.")

    def _load(self):
        # Looked up after the capability check, so another client's boost is answered as not found (BST-009).
        self.current = services.scoped_boost(self.request.membership, self.kwargs["pk"])

    def get(self, request, *args, **kwargs):
        self._load()
        return super().get(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        self._load()
        return super().post(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        # UXC-58: the tasks attached to this boost, so the owner can follow what is happening.
        context["boost"] = self.current
        context["breadcrumbs"] = crumbs((_("Boosts"), reverse("boosts_list")), (_("Edit"), None))
        context["tasks"] = visible_tasks(self.request.membership).filter(boost=self.current).order_by("due_date", "id")
        return context

    def get_initial(self):
        boost = self.current
        return {
            "date": boost.date,
            "client_pk": str(boost.client_id),
            "theme": boost.theme,
            "content_link": boost.content_link,
            "audience": boost.audience,
            "metric": boost.metric,
            "budget": "" if boost.budget is None else str(boost.budget).replace(".", ","),
            "duration_days": boost.duration_days,
            "before": boost.before,
            "after": boost.after,
            "spent": "" if boost.spent is None else str(boost.spent).replace(".", ","),
            "spent_currency": boost.spent_currency,
            "budget_currency": boost.budget_currency,
            "status": boost.status,
            "phase": boost.phase,
            "result": boost.result,
        }

    def _save(self, values):
        return services.update_boost(self.request.membership, self.current.pk, **values)


class BoostDeleteView(_BoostMixin, View):
    def post(self, request, pk):
        run_action(request, lambda: services.delete_boost(request.membership, pk), _("Boost deleted."))
        return redirect(reverse("boosts_list"))
