"""Estimated margin per client and the alerts of what was agreed (DLV-205; FIN-002, FIN-033, FIN-034, D-203).

For one month: income due, minus the client's expenses due, minus the hours of the team at each person's cost.
Owner only (FIN-007). When something needed is missing the margin is N/D with the reason, never a guess.
"""

from collections import defaultdict
from decimal import ROUND_HALF_UP, Decimal

from django.db import transaction

from apps.accounts.models import Membership
from apps.accounts.permissions import Capability, require_capability
from apps.accounts.roles import Role
from apps.clients.queries import visible_clients
from apps.core.audit import record_event
from apps.core.currency import CENT, company_currencies
from apps.core.exceptions import DomainError, NotFound
from apps.core.timezones import company_today
from apps.production.domain.content import ApprovalDecision, ApprovalStage
from apps.production.models import Approval

from .models import CategoryType, ClientScope, FinanceEntry, PersonRate, TimeEntry

NO_RATE = "Someone who worked on it has no hourly cost."
MORE_THAN_ONE_CURRENCY = "The amounts are in more than one currency."
NO_INCOME = "No income this month."


# --- the cost of an hour ---------------------------------------------------------------------------------------------


def people_with_rates(membership):
    """The team, each with the current cost and the older ones."""
    require_capability(membership, Capability.MANAGE_FINANCE)
    today = company_today(membership.organization)
    people = Membership.objects.filter(organization=membership.organization).exclude(
        role=Role.CLIENT.value).select_related("user").prefetch_related("rates")
    return [
        {"member": person, "rates": list(person.rates.all()),
         "current": next((rate for rate in person.rates.all() if rate.starts_on <= today), None)}
        for person in people
    ]


@transaction.atomic
def set_rate(membership, member_pk, *, amount, starts_on):
    """The cost from a day on. The same day again corrects it; earlier days keep the earlier cost."""
    require_capability(membership, Capability.MANAGE_FINANCE)
    member = Membership.objects.filter(organization=membership.organization, pk=member_pk).exclude(
        role=Role.CLIENT.value).first()
    if member is None:
        raise NotFound("Person not found.")
    if starts_on is None:
        raise DomainError("Enter the day from which this cost applies.")
    rate, _created = PersonRate.objects.update_or_create(
        membership=member, starts_on=starts_on,
        defaults={"organization": membership.organization, "amount": amount,
                  "currency": company_currencies(membership.organization)[0][0]},
    )
    record_event(  # who and from when; the amount stays out of the audit trail (FIN-028)
        organization=membership.organization, actor=membership.user, action="finance.rate_set", entity=rate,
        metadata={"member": str(member.pk), "starts_on": starts_on.isoformat()},
    )
    return rate


def _rate_on(rates, day):
    return next((rate for rate in rates if rate.starts_on <= day), None)


# --- what was agreed with the client ---------------------------------------------------------------------------------


def _limit(raw, highest):
    raw = str(raw or "").strip()
    if not raw:
        return None
    if not raw.isdigit() or int(raw) > highest:
        raise DomainError("Enter a whole number from 0 to {highest}, or leave it empty.", highest=highest)
    return int(raw)


@transaction.atomic
def save_scope(membership, client, *, minimum_margin, monthly_hours, revisions_per_post):
    require_capability(membership, Capability.MANAGE_FINANCE)
    if not visible_clients(membership, include_archived=True).filter(pk=client.pk).exists():
        raise NotFound("Client not found.")
    values = {
        "minimum_margin": _limit(minimum_margin, 100),
        "monthly_hours": _limit(monthly_hours, 5000),
        "revisions_per_post": _limit(revisions_per_post, 100),
    }
    scope, _created = ClientScope.objects.update_or_create(
        client=client, defaults={"organization": membership.organization, **values})
    record_event(
        organization=membership.organization, actor=membership.user, action="finance.scope_set", entity=scope,
        metadata={"client": str(client.pk)},
    )
    return scope


# --- the month -------------------------------------------------------------------------------------------------------


def month_margins(membership, first, last, only=None):
    """One row per client with an active record, or with money or hours in the month."""
    require_capability(membership, Capability.MANAGE_FINANCE)
    organization = membership.organization
    clients = visible_clients(membership, include_archived=True)
    if only is not None:
        clients = clients.filter(pk=only.pk)
    clients = list(clients.select_related("scope").order_by("name", "pk"))
    money, hours = defaultdict(list), defaultdict(list)
    for entry in FinanceEntry.objects.filter(
            organization=organization, client__in=clients, due_date__range=(first, last)):
        money[entry.client_id].append(entry)
    for entry in TimeEntry.objects.filter(
            organization=organization, client__in=clients, day__range=(first, last)).select_related("membership__user"):
        hours[entry.client_id].append(entry)
    rates = defaultdict(list)
    for rate in PersonRate.objects.filter(organization=organization):  # newest first
        rates[rate.membership_id].append(rate)
    revisions = _revisions(organization, clients, first, last)
    rows = []
    for client in clients:
        if client.archived_at is not None and not money[client.pk] and not hours[client.pk]:
            continue
        rows.append(_row(client, money[client.pk], hours[client.pk], rates, revisions[client.pk]))
    return rows


def _row(client, money, hours, rates, revisions):
    income = sum((e.amount for e in money if e.type == CategoryType.INCOME.value), Decimal(0))
    expenses = sum((e.amount for e in money if e.type == CategoryType.EXPENSE.value), Decimal(0))
    currencies = {entry.currency for entry in money}
    hours_cost, missing_rate = Decimal(0), False
    people = defaultdict(int)
    for entry in hours:
        people[entry.membership] += entry.minutes
        rate = _rate_on(rates[entry.membership_id], entry.day)
        if rate is None:
            missing_rate = True
            continue
        currencies.add(rate.currency)
        hours_cost += rate.amount * entry.minutes / 60
    hours_cost = hours_cost.quantize(CENT, rounding=ROUND_HALF_UP)
    minutes = sum(people.values())

    reason = ""
    if len(currencies) > 1:
        reason = MORE_THAN_ONE_CURRENCY
    elif missing_rate:
        reason = NO_RATE
    elif not income:
        reason = NO_INCOME
    margin = None if reason in (MORE_THAN_ONE_CURRENCY, NO_RATE) else income - expenses - hours_cost
    percent = None if reason else int((margin * 100 / income).quantize(Decimal(1), rounding=ROUND_HALF_UP))
    row = {
        "client": client, "scope": getattr(client, "scope", None), "minutes": minutes, "people": dict(people),
        "currency": next(iter(currencies)) if len(currencies) == 1 else None,
        "income": income, "expenses": expenses, "hours_cost": None if missing_rate else hours_cost,
        "margin": margin, "percent": percent, "reason": reason, "revisions": revisions,
    }
    row["alerts"] = _alerts(row)
    return row


def _alerts(row):
    """The limits the owner typed and this month went past. No limit, no alert."""
    scope, alerts = row["scope"], []
    if scope is None:
        return alerts
    if scope.minimum_margin is not None and row["percent"] is not None and row["percent"] < scope.minimum_margin:
        alerts.append("low_margin")
    if scope.monthly_hours is not None and row["minutes"] > scope.monthly_hours * 60:
        alerts.append("over_hours")
    if scope.revisions_per_post is not None and any(
            post["count"] > scope.revisions_per_post for post in row["revisions"]):
        alerts.append("over_revisions")
    return alerts


def _revisions(organization, clients, first, last):
    """{client id: posts the client sent back this month, with how many times in all}."""
    asked = Approval.objects.filter(
        organization=organization, content__client__in=clients, content__deleted_at__isnull=True,
        stage=ApprovalStage.CLIENT.value, decision=ApprovalDecision.CHANGES_REQUESTED.value,
    )
    this_month = asked.filter(created_at__date__range=(first, last)).values("content_id")
    posts = {}
    for approval in asked.filter(content_id__in=this_month).select_related("content"):
        post = posts.setdefault(approval.content_id, {"content": approval.content, "count": 0})
        post["count"] += 1
    by_client = defaultdict(list)
    for post in posts.values():
        by_client[post["content"].client_id].append(post)
    return by_client
