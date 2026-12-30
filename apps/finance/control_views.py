"""Pages for invoices, margin, the cost of an hour and the team's hours (DLV-205, DLV-206).

The rules are in invoices.py, margin.py and hours.py. Everything but the hours page is owner only (FIN-007).
"""

from django.contrib import messages
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.dateparse import parse_date
from django.utils.translation import gettext
from django.utils.translation import gettext_lazy as _

from apps.accounts.mixins import CapabilityRequiredMixin
from apps.accounts.permissions import Capability
from apps.clients.queries import visible_clients
from apps.core.breadcrumbs import crumbs
from apps.core.currency import company_currencies, format_money
from apps.core.http import action_error, run_action
from apps.core.pagination import LIST_PAGE_SIZE, paged
from apps.core.timezones import company_today

from . import hours, invoices, margin
from .entries import month_bounds
from .money import parse_amount
from .views import ScopedView, _month_key, _month_param, _shift

ALERT_LABELS = {
    "low_margin": _("Margin below the minimum"),
    "over_hours": _("More hours than agreed"),
    "over_revisions": _("More revisions than agreed"),
}
STATE_LABELS = {
    invoices.OPEN: _("Waiting for payment"), invoices.PAID: _("Paid"),
    invoices.OVERDUE: _("Overdue"), invoices.CANCELED: _("Canceled"),
}


def _date(raw):
    try:
        return parse_date(raw or "")
    except ValueError:
        return None


def _duration(minutes):
    return f"{minutes // 60}h{minutes % 60:02d}"


def _month_context(request):
    today = company_today(request.membership.organization)
    year, month = _month_param(request.GET.get("month"), today)
    first, last = month_bounds(year, month)
    return first, last, {
        "month_first": first, "month_key": _month_key(year, month), "today": today,
        "previous_url": f"?month={_month_key(*_shift(year, month, -1))}",
        "next_url": f"?month={_month_key(*_shift(year, month, 1))}",
    }


class FinanceView(CapabilityRequiredMixin, ScopedView):
    required_capability = Capability.MANAGE_FINANCE


class InvoiceListView(FinanceView):
    def get(self, request):
        rows = invoices.invoices(request.membership)
        page = paged(request, rows, "page", LIST_PAGE_SIZE)
        for invoice in page:
            invoice.state_label = STATE_LABELS[invoice.state]
            invoice.amount_display = format_money(invoice.amount, invoice.currency)
        return render(request, "finance/invoices.html", {
            "tab": "invoices", "invoices": page, "clients": visible_clients(request.membership).order_by("name")})


class InvoiceCreateView(FinanceView):
    """`client` chooses whose entries are shown."""

    def get(self, request):
        return self._page(request, invoices.client_for_invoice(request.membership, request.GET.get("client")), {}, [])

    def post(self, request):
        client = invoices.client_for_invoice(request.membership, request.POST.get("client"))
        chosen = request.POST.getlist("entry")
        error = action_error(lambda: invoices.issue(
            request.membership, client, number=request.POST.get("number"), url=request.POST.get("url"),
            issued_on=_date(request.POST.get("issued_on")), entry_pks=chosen))
        if error:
            messages.error(request, error)
            return self._page(request, client, request.POST, chosen)
        messages.success(request, gettext("Invoice recorded."))
        return redirect("finance_invoices")

    def _page(self, request, client, typed, chosen):
        entries = list(invoices.entries_to_invoice(request.membership, client))
        for entry in entries:
            entry.chosen = str(entry.pk) in chosen
            entry.money = format_money(entry.amount, entry.currency)
        today = company_today(request.membership.organization)
        return render(request, "finance/invoice_form.html", {
            "client": client, "entries": entries, "typed": typed, "today": today,
            "issued_on": typed.get("issued_on") or today.isoformat(),
            "breadcrumbs": crumbs((_("Finance"), reverse("finance_entries")),
                                  (_("Invoices"), reverse("finance_invoices")), (_("Record an invoice"), None)),
        })


class InvoiceCancelView(FinanceView):
    http_method_names = ["post"]

    def post(self, request, pk):
        run_action(request, lambda: invoices.cancel(request.membership, pk),
                   success_message="Invoice canceled. Its entries can go on another one.")
        return redirect("finance_invoices")


def _show(row):
    """The figures of a margin row as text. What is not known is N/D, never zero."""
    unknown = "N/D"
    code = row["currency"]

    def money(amount):
        return unknown if amount is None or code is None and amount else format_money(amount, code or "BRL")

    row.update(
        income_text=money(row["income"]), expenses_text=money(row["expenses"]),
        hours_text=_duration(row["minutes"]), hours_cost_text=money(row["hours_cost"]),
        margin_text=money(row["margin"]), percent_text=unknown if row["percent"] is None else f"{row['percent']}%",
        reason_text=gettext(row["reason"]) if row["reason"] else "",
        alert_labels=[ALERT_LABELS[alert] for alert in row["alerts"]],
    )
    return row


class MarginView(FinanceView):
    def get(self, request):
        first, last, context = _month_context(request)
        rows = [_show(row) for row in margin.month_margins(request.membership, first, last)]
        return render(request, "finance/margin.html", {**context, "tab": "margin", "rows": rows})


class ClientMarginView(FinanceView):
    """One client: the month, who worked on it, the revisions, and what was agreed."""

    def get(self, request, pk):
        return self._page(request, invoices.client_for_invoice(request.membership, pk))

    def post(self, request, pk):
        client = invoices.client_for_invoice(request.membership, pk)
        names = ("minimum_margin", "monthly_hours", "revisions_per_post")
        typed = {name: request.POST.get(name, "") for name in names}
        error = action_error(lambda: margin.save_scope(request.membership, client, **typed))
        if error:
            messages.error(request, error)
            return self._page(request, client, typed)
        messages.success(request, gettext("Agreement saved."))
        return redirect(request.get_full_path())

    def _page(self, request, client, typed=None):
        first, last, context = _month_context(request)
        rows = margin.month_margins(request.membership, first, last, only=client)
        row = _show(rows[0]) if rows else None
        people = [(person.user.get_full_name() or person.user.email, _duration(minutes))
                  for person, minutes in (row["people"].items() if row else ())]
        return render(request, "finance/client_margin.html", {
            **context, "client": client, "row": row, "people": people,
            "agreed": typed or getattr(client, "scope", None),
            "breadcrumbs": crumbs((_("Finance"), reverse("finance_entries")),
                                  (_("Margin"), f"{reverse('finance_margin')}?month={context['month_key']}"),
                                  (client.name, None)),
        })


class RatesView(FinanceView):
    def get(self, request):
        people = margin.people_with_rates(request.membership)
        for person in people:
            person["current_text"] = (
                format_money(person["current"].amount, person["current"].currency) if person["current"] else "N/D")
            person["older"] = [(rate.starts_on, format_money(rate.amount, rate.currency)) for rate in person["rates"]]
        return render(request, "finance/rates.html", {
            "people": people, "today": company_today(request.membership.organization),
            "currency": company_currencies(request.membership.organization)[0][1],
            "breadcrumbs": crumbs((_("Finance"), reverse("finance_entries")), (_("Margin"), reverse("finance_margin")),
                                  (_("Hourly cost"), None)),
        })

    def post(self, request):
        run_action(request, lambda: margin.set_rate(
            request.membership, request.POST.get("person"), amount=parse_amount(request.POST.get("amount")),
            starts_on=_date(request.POST.get("starts_on")),
        ), success_message="Hourly cost saved.")
        return redirect("finance_rates")


class HoursView(CapabilityRequiredMixin, ScopedView):
    """A person's own hours, by month (FIN-032)."""

    required_capability = Capability.ACCESS_INTERNAL

    def get(self, request):
        return self._page(request, {})

    def post(self, request):
        error = action_error(lambda: hours.add(
            request.membership, client_pk=request.POST.get("client"), day=_date(request.POST.get("day")),
            hours=request.POST.get("hours"), minutes=request.POST.get("minutes"), note=request.POST.get("note")))
        if error:
            messages.error(request, error)
            return self._page(request, request.POST)
        messages.success(request, gettext("Hours saved."))
        return redirect("my_hours")

    def _page(self, request, typed):
        first, last, context = _month_context(request)
        rows = list(hours.my_hours(request.membership, first, last))
        for row in rows:
            row.duration = _duration(row.minutes)
        return render(request, "finance/hours.html", {
            **context, "typed": typed, "day": typed.get("day") or context["today"].isoformat(),
            "total": _duration(sum(row.minutes for row in rows)), "rows": paged(request, rows, "page", LIST_PAGE_SIZE),
            "clients": visible_clients(request.membership).order_by("name"),
            "breadcrumbs": crumbs((_("Agenda"), reverse("content_calendar")), (_("My hours"), None)),
        })


class HoursDeleteView(CapabilityRequiredMixin, ScopedView):
    required_capability = Capability.ACCESS_INTERNAL
    http_method_names = ["post"]

    def post(self, request, pk):
        run_action(request, lambda: hours.delete(request.membership, pk), success_message="Hours deleted.")
        return redirect("my_hours")
