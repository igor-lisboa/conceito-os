"""The team agenda, "Pauta" (CAL-021 to CAL-030, D-72, G-20).

Pure helpers for the two views and the filters. The queries start from visible_tasks, so the client wall
(SEC-017) holds: nobody gets a task of a client they cannot see.
"""

import calendar
import datetime as dt

from django import forms
from django.utils.translation import gettext_lazy as _

from apps.accounts.models import Membership
from apps.accounts.roles import Role
from apps.clients.queries import visible_clients

NO_ONE = "none"  # the filter value and the row for tasks without a person (CAL-022)
VIEWS = ("people", "month")


def month_start(text):
    try:
        year, month = (int(part) for part in text.split("-"))
        return dt.date(year, month, 1)
    except (ValueError, AttributeError):
        return None


def shift_month(day, months):
    index = day.year * 12 + (day.month - 1) + months
    return dt.date(index // 12, index % 12 + 1, 1)


def month_end(first):
    return shift_month(first, 1) - dt.timedelta(days=1)


def month_days(first):
    return [first + dt.timedelta(days=index) for index in range((month_end(first) - first).days + 1)]


def month_weeks(first):
    """Weeks Monday to Sunday, as the content calendar shows them."""
    return calendar.Calendar(firstweekday=0).monthdatescalendar(first.year, first.month)


class AgendaFilterForm(forms.Form):
    """Person and client filters (CAL-026). Empty means no filter; "No one" means tasks without a person."""

    owner = forms.ChoiceField(label=_("Person"), choices=[], required=False)
    client = forms.ModelChoiceField(label=_("Client"), queryset=None, required=False)

    def __init__(self, *args, membership, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["client"].queryset = visible_clients(membership)
        people = internal_people(membership)
        self.fields["owner"].choices = (
            [("", _("Everyone")), (NO_ONE, _("No one"))]
            + [(str(person.user_id), person.user.get_full_name() or person.user.username) for person in people]
        )

    def chosen_owner(self):
        return self.cleaned_data.get("owner", "") if self.is_valid() else ""

    @property
    def active(self):
        return any(self.data.get(name) for name in self.fields)


def internal_people(membership):
    """Team members who can hold a task: everyone who is not an end client."""
    return list(
        Membership.objects.filter(organization=membership.organization)
        .exclude(role=Role.CLIENT.value)
        .select_related("user")
        .order_by("user__first_name", "user__username")
    )


def apply_filters(queryset, form):
    """Narrow a task queryset by the chosen person and client."""
    if not form.is_valid():
        return queryset
    owner = form.chosen_owner()
    if owner == NO_ONE:
        queryset = queryset.filter(owner__isnull=True)
    elif owner:
        queryset = queryset.filter(owner_id=owner)
    if form.cleaned_data.get("client"):
        queryset = queryset.filter(client=form.cleaned_data["client"])
    return queryset


def people_rows(people, tasks, days, chosen_owner):
    """One row per team member and one for "No one", each with one cell per day of the month.

    A chosen person keeps only that person's row; the filter "No one" keeps only the "No one" row.
    Each cell is {date, tasks}: the row's tasks on that day.
    """
    by_owner = {}
    for task in tasks:
        by_owner.setdefault(task.owner_id, {}).setdefault(task.due_date, []).append(task)
    rows = []
    if chosen_owner != NO_ONE:
        for person in people:
            if chosen_owner and chosen_owner != str(person.user_id):
                continue
            rows.append({
                "label": person.user.get_full_name() or person.user.username,
                "cells": [{"date": day, "tasks": by_owner.get(person.user_id, {}).get(day, [])} for day in days],
            })
    if chosen_owner in ("", NO_ONE):
        unassigned = by_owner.get(None, {})
        rows.append({"label": None, "cells": [{"date": day, "tasks": unassigned.get(day, [])} for day in days]})
    return rows


def tag_legend():
    """The six tags with their labels, in the order of CAL-023."""
    from apps.tasks.models import TaskTag

    return [{"key": tag.value, "label": tag.label} for tag in TaskTag]
