"""The owner's finance pages: categories (DLV-070) and entries (DLV-071).

Only the owner gets through (CapabilityRequiredMixin answers everyone else with 403). The rules are in the services.
"""


from datetime import date
from decimal import Decimal

from django.contrib import messages
from django.http import Http404
from django.shortcuts import redirect
from django.urls import reverse
from django.utils.translation import gettext
from django.utils.translation import gettext_lazy as _
from django.views import View
from django.views.generic import FormView, TemplateView

from apps.accounts.mixins import CapabilityRequiredMixin
from apps.accounts.permissions import Capability
from apps.clients.queries import visible_clients
from apps.core.breadcrumbs import crumbs
from apps.core.exceptions import DomainError, NotFound
from apps.core.http import run_action, translated_message
from apps.core.timezones import company_today

from . import annual, cashflow, entries, services
from .forms import EntryForm
from .models import CategoryType, FinanceCategory
from .money import format_brl, parse_balance
from .recurring import create_recurring, stop_repeating, update_future


class CategoryListView(CapabilityRequiredMixin, TemplateView):
    required_capability = Capability.MANAGE_FINANCE
    template_name = "finance/categories.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["groups"] = services.categories_by_type(self.request.membership)
        context["type_choices"] = [(t.value, gettext(t.label)) for t in CategoryType]
        return context


class _CategoryAction(CapabilityRequiredMixin, View):
    required_capability = Capability.MANAGE_FINANCE
    success_message = None

    def act(self, membership, request, pk):
        raise NotImplementedError

    def post(self, request, pk=None):
        run_action(request, lambda: self.act(request.membership, request, pk), self.success_message)
        return redirect(reverse("finance_categories"))


class CategoryCreateView(_CategoryAction):
    success_message = "Category added."

    def act(self, membership, request, pk):
        services.create_category(membership, request.POST.get("type", ""), request.POST.get("name", ""))


class CategoryRenameView(_CategoryAction):
    success_message = "Category renamed."

    def act(self, membership, request, pk):
        services.rename_category(membership, pk, request.POST.get("name", ""))


class CategoryArchiveView(_CategoryAction):
    success_message = "Category archived."

    def act(self, membership, request, pk):
        services.archive_category(membership, pk)


# --- entries -----------------------------------------------------------------------------------------------------


def _month_param(text, today):
    """'YYYY-MM' from the query string; the company's current month when missing or invalid."""
    try:
        year, month = (int(part) for part in (text or "").split("-"))
        if not 1 <= month <= 12:
            raise ValueError
        return year, month
    except ValueError:
        return today.year, today.month


def _shift(year, month, delta):
    index = year * 12 + (month - 1) + delta
    return index // 12, index % 12 + 1


def _month_key(year, month):
    return f"{year:04d}-{month:02d}"


def _totals_rows(totals):
    rows = []
    for label, key in ((_("Realized"), "realized"), (_("Forecast"), "forecast")):
        income = totals[key]["income"]
        expense = totals[key]["expense"]
        rows.append({
            "label": label,
            "income": format_brl(income),
            "expense": format_brl(expense),
            "profit": format_brl(income - expense),
            "profit_negative": income - expense < 0,
        })
    return rows


class EntriesView(CapabilityRequiredMixin, TemplateView):
    """The Entries tab (FIN-010, FIN-024): a month of entries, its totals and the row actions."""

    required_capability = Capability.MANAGE_FINANCE
    template_name = "finance/entries.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        membership = self.request.membership
        today = company_today(membership.organization)
        year, month = _month_param(self.request.GET.get("month"), today)
        status_filter = self.request.GET.get("status", "all")
        if status_filter not in entries.STATUS_FILTERS:
            status_filter = "all"
        first, last = entries.month_bounds(year, month)
        rows = entries.month_entries(membership, first, last, status_filter)
        for entry in rows:
            entry.amount_display = format_brl(entry.amount)
        previous = _shift(year, month, -1)
        following = _shift(year, month, 1)
        context.update({
            "month_first": first,
            "month_key": _month_key(year, month),
            "previous_month": _month_key(*previous),
            "next_month": _month_key(*following),
            "entries": rows,
            "status_filter": status_filter,
            "status_filters": [(value, label) for value, label in (
                ("all", _("All")), ("pending", _("Pending")), ("paid", _("Paid")), ("overdue", _("Overdue")),
            )],
            "totals": _totals_rows(entries.month_totals(membership, first, last)),
            "status_choices": [("pending", _("Pending")), ("paid", _("Paid"))],
            "opening_display": _opening_display(membership, year, month),
            "tab": "entries",
        })
        return context


def _opening_display(membership, year, month):
    """The month's opening balance for the page: an amount, or N/D when none can be carried (FIN-022)."""
    _source, amount = cashflow.opening_balance(membership, year, month)
    return "N/D" if amount is None else format_brl(amount)


class CashFlowView(CapabilityRequiredMixin, TemplateView):
    """The Cash flow tab (DLV-074; FIN-020 to FIN-025): opening balance, Realized and Forecast, by category."""

    required_capability = Capability.MANAGE_FINANCE
    template_name = "finance/cash_flow.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        membership = self.request.membership
        today = company_today(membership.organization)
        year, month = _month_param(self.request.GET.get("month"), today)
        flow = cashflow.month_cash_flow(membership, year, month)
        rows = []
        for label, key in ((_("Realized"), "realized"), (_("Forecast"), "forecast")):
            figures = flow["rows"][key]
            rows.append({
                "label": label,
                "income": format_brl(figures["income"]),
                "expense": format_brl(figures["expense"]),
                "profit": format_brl(figures["profit"]),
                "profit_negative": figures["profit"] < 0,
                "opening": "N/D" if figures["opening"] is None else format_brl(figures["opening"]),
                "closing": "N/D" if figures["closing"] is None else format_brl(figures["closing"]),
                "closing_negative": figures["closing"] is not None and figures["closing"] < 0,
            })
        categories = [
            {
                "type_label": _("Income") if item["type"] == CategoryType.INCOME.value else _("Expense"),
                "name": item["name"],
                "realized": format_brl(item["realized"]),
                "forecast": format_brl(item["forecast"]),
            }
            for item in cashflow.category_totals(membership, year, month)
        ]
        previous = _shift(year, month, -1)
        following = _shift(year, month, 1)
        context.update({
            "month_first": entries.month_bounds(year, month)[0],
            "month_key": _month_key(year, month),
            "previous_month": _month_key(*previous),
            "next_month": _month_key(*following),
            "opening_source": flow["opening_source"],
            "opening_display": "N/D" if flow["opening"] is None else format_brl(flow["opening"]),
            "opening_value": "" if flow["opening"] is None else str(flow["opening"]),
            "cash_rows": rows,
            "categories": categories,
            "tab": "cash_flow",
        })
        return context


class AnnualView(CapabilityRequiredMixin, TemplateView):
    """The Annual view tab (DLV-075; FIN-026): a bar chart per month, the year totals and a 12-month table."""

    required_capability = Capability.MANAGE_FINANCE
    template_name = "finance/annual.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        membership = self.request.membership
        today = company_today(membership.organization)
        year = _year_param(self.request.GET.get("year"), today)
        rows = annual.year_rows(membership, year)
        totals = annual.year_totals(rows)
        peak = max(
            [row[key][field] for row in rows for key in ("realized", "forecast") for field in ("income", "expense")]
            + [Decimal("1")]
        )
        table = []
        for row in rows:
            cells = {}
            for key in ("realized", "forecast"):
                figures = row[key]
                cells[key] = {
                    "income": format_brl(figures["income"]),
                    "expense": format_brl(figures["expense"]),
                    "profit": format_brl(figures["profit"]),
                    "profit_negative": figures["profit"] < 0,
                    "closing": "N/D" if figures["closing"] is None else format_brl(figures["closing"]),
                }
            realized = row["realized"]
            table.append({
                "month_date": date(year, row["month"], 1),
                # The chart shows the Realized figures; the table below it has both (FIN-026).
                "income_pct": int(realized["income"] * 100 / peak),
                "expense_pct": int(realized["expense"] * 100 / peak),
                "cells": cells,
            })
        year_figures = {}
        for key in ("realized", "forecast"):
            figures = totals[key]
            year_figures[key] = {
                "income": format_brl(figures["income"]),
                "expense": format_brl(figures["expense"]),
                "profit": format_brl(figures["profit"]),
                "profit_negative": figures["profit"] < 0,
                "closing": "N/D" if figures["closing"] is None else format_brl(figures["closing"]),
            }
        context.update({
            "year": year,
            "previous_year": year - 1,
            "next_year": year + 1,
            "months": table,
            "year_totals": year_figures,
            "tab": "annual",
        })
        return context


def _year_param(text, today):
    try:
        year = int(text or "")
        if not 2000 <= year <= 2100:
            raise ValueError
        return year
    except ValueError:
        return today.year


class OpeningBalanceView(CapabilityRequiredMixin, View):
    """Types or corrects the opening balance of one month (FIN-020, FIN-021)."""

    required_capability = Capability.MANAGE_FINANCE

    def post(self, request):
        today = company_today(request.membership.organization)
        year, month = _month_param(request.POST.get("month"), today)

        def act():
            amount = None
            raw = request.POST.get("amount", "")
            if raw.strip():
                amount = parse_balance(raw)
            cashflow.set_opening_balance(request.membership, year, month, amount)

        run_action(request, act, "Opening balance saved.")
        return redirect(f"{reverse('finance_cash_flow')}?month={_month_key(year, month)}")


class ScopedView(View):
    """A scope miss (another organization's id, or a missing one) is a 404, after the capability check."""

    def dispatch(self, request, *args, **kwargs):
        try:
            return super().dispatch(request, *args, **kwargs)
        except NotFound:
            raise Http404("Not found.") from None


class _EntryFormView(CapabilityRequiredMixin, ScopedView, FormView):
    required_capability = Capability.MANAGE_FINANCE
    form_class = EntryForm
    template_name = "finance/entry_form.html"
    current_entry = None

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        membership = self.request.membership
        categories = FinanceCategory.objects.filter(organization=membership.organization, archived_at__isnull=True)
        if self.current_entry is not None:
            # an archived category stays on an old entry, so it can still be shown (FIN-019)
            categories = FinanceCategory.objects.filter(
                organization=membership.organization,
                pk__in=[*categories.values_list("pk", flat=True), self.current_entry.category_id],
            )
        kwargs["categories"] = categories
        kwargs["clients"] = visible_clients(membership, include_archived=True)
        kwargs["creating"] = self.current_entry is None
        kwargs["repeating"] = self.current_entry is not None and self.current_entry.series_id is not None
        return kwargs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["entry"] = self.current_entry
        current = _("Edit entry") if self.current_entry else _("New entry")
        context["breadcrumbs"] = crumbs((_("Finance"), reverse("finance_entries")), (current, None))
        return context

    def _save(self, form):
        raise NotImplementedError

    def form_valid(self, form):
        try:
            entry = self._save(form)
        except DomainError as error:
            form.add_error(None, translated_message(error))
            return self.form_invalid(form)
        messages.success(self.request, gettext("Entry saved."))
        return redirect(f"{reverse('finance_entries')}?month={_month_key(entry.due_date.year, entry.due_date.month)}")

    def _data(self, form):
        data = form.cleaned_data
        return {
            "description": data["description"],
            "entry_type": data["entry_type"],
            "category_pk": data["category"].pk,
            "amount": data["amount"],
            "due_date": data["due_date"],
            "client_pk": data["client"].pk if data.get("client") else None,
            "notes": data.get("notes", ""),
            "status": data["status"],
            "paid_on": data.get("paid_on"),
        }


class EntryCreateView(_EntryFormView):
    def get_initial(self):
        return {"due_date": company_today(self.request.membership.organization), "status": "pending"}

    def _save(self, form):
        membership = self.request.membership
        values = self._data(form)
        values.pop("scope", None)
        if form.cleaned_data.get("repeats"):
            due_date = values.pop("due_date")
            day = form.cleaned_data.get("repeat_day") or due_date.day
            created = create_recurring(
                membership, due_date=due_date, day_of_month=day,
                frequency=form.cleaned_data["frequency"], **values,
            )
            return created[0]
        return entries.create_entry(membership, **values)


class EntryUpdateView(_EntryFormView):
    def get(self, request, *args, **kwargs):
        self.current_entry = entries.scoped_entry(request.membership, kwargs["pk"])
        return super().get(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        self.current_entry = entries.scoped_entry(request.membership, kwargs["pk"])
        return super().post(request, *args, **kwargs)

    def get_initial(self):
        entry = self.current_entry
        return {
            "description": entry.description,
            "entry_type": entry.type,
            "category": entry.category_id,
            "amount": str(entry.amount).replace(".", ","),
            "due_date": entry.due_date,
            "client": entry.client_id,
            "status": entry.status,
            "paid_on": entry.paid_at.date() if entry.paid_at else None,
            "notes": entry.notes,
        }

    def _save(self, form):
        membership = self.request.membership
        scope = form.cleaned_data.get("scope") or "one"
        values = self._data(form)
        values.pop("scope", None)
        entry = entries.update_entry(membership, self.current_entry, **values)
        if scope == "future" and entry.series_id is not None:
            update_future(membership, entry.pk, {
                "description": entry.description,
                "type": entry.type,
                "category": entry.category,
                "amount": entry.amount,
                "client": entry.client,
                "notes": entry.notes,
            })
        return entry


class EntryDeleteView(CapabilityRequiredMixin, ScopedView):
    required_capability = Capability.MANAGE_FINANCE

    def post(self, request, pk):
        membership = request.membership
        entry = entries.scoped_entry(membership, pk)
        month = _month_key(entry.due_date.year, entry.due_date.month)
        run_action(request, lambda: entries.delete_entry(membership, pk), "Entry deleted.")
        return redirect(f"{reverse('finance_entries')}?month={month}")


class StopRepeatingView(CapabilityRequiredMixin, ScopedView):
    """Remove the series' future pending entries after this one (FIN-015). Paid entries stay."""

    required_capability = Capability.MANAGE_FINANCE

    def post(self, request, pk):
        membership = request.membership
        entry = entries.scoped_entry(membership, pk)
        month = _month_key(entry.due_date.year, entry.due_date.month)
        run_action(request, lambda: stop_repeating(membership, pk), "Repeats stopped.")
        return redirect(f"{reverse('finance_entries')}?month={month}")


class EntryStatusView(CapabilityRequiredMixin, ScopedView):
    """Mark an entry paid or pending in its row (FIN-012)."""

    required_capability = Capability.MANAGE_FINANCE

    def post(self, request, pk):
        membership = request.membership
        entry = entries.scoped_entry(membership, pk)
        month = _month_key(entry.due_date.year, entry.due_date.month)
        status = request.POST.get("status", "")
        run_action(
            request,
            lambda: entries.set_status(membership, pk, status),
            "Status saved.",
        )
        return redirect(f"{reverse('finance_entries')}?month={month}")
