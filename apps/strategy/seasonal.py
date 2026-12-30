"""Choosing seasonal dates for a client and preparing them (CAL-007 to CAL-009, CAL-046; D-205).

Nothing goes on a client's calendar by itself: the page suggests by line of business and a person chooses (CAL-008).
"""

import datetime as dt

from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext
from django.utils.translation import gettext_lazy as _

from apps.accounts.permissions import Capability, require_capability
from apps.core.exceptions import DomainError, NotFound
from apps.core.timezones import company_today
from apps.tasks.models import Task, TaskTag

from .access import audit, require_client
from .models import AgencyDate, SeasonalLeadTime, SeasonalPick, SeasonalProfile
from .seasonal_dates import CATALOGUE, KINDS, SEGMENTS

MAX_LEAD_DAYS = 365
# The stages of CAL-009, in the order the work happens, and the agenda tag of the task each one makes.
STAGES = (
    ("planning", _("Planning"), TaskTag.PLANNING),
    ("shooting", _("Shooting"), TaskTag.CAPTURE),
    ("design", _("Design"), TaskTag.ART),
    ("review", _("Internal review"), TaskTag.EDITING),
    ("approval", _("Client approval"), TaskTag.APPROVAL),
)


def _clean_segments(codes):
    return [code for code, _label in SEGMENTS if code in codes]


def dates_of_year(organization, year):
    """The catalogue and the agency's own dates of one year, in order. Each has its source (CAL-007)."""
    rows = [
        {"key": date.key, "name": str(date.name), "day": date.day_in(year), "kind": KINDS[date.kind],
         "source": date.source, "source_url": date.source_url, "segments": set(date.segments),
         "movable": date.movable, "own": False}
        for date in CATALOGUE
    ]
    rows += [
        {"key": str(own.pk), "name": own.name, "day": own.day, "kind": _("Added by the agency"), "source": own.source,
         "source_url": "", "segments": set(own.segments), "movable": False, "own": True}
        for own in AgencyDate.objects.filter(organization=organization, day__year=year)
    ]
    return sorted(rows, key=lambda row: (row["day"], row["name"]))


def segments_of(client):
    profile = SeasonalProfile.objects.filter(client=client).first()
    return profile.segments if profile else []


def save_segments(membership, client, codes):
    require_client(membership, client)
    profile, _created = SeasonalProfile.objects.update_or_create(
        client=client, defaults={"organization": client.organization, "segments": _clean_segments(codes)})
    audit(membership, "seasonal.segments_changed", profile, segments=profile.segments)


def suggestions(client, year):
    """(suggested, others) for the client, from today on. No line of business chosen = nothing is suggested."""
    today, mine = company_today(client.organization), set(segments_of(client))
    labels = dict(SEGMENTS)
    chosen = {(pick.key, pick.day) for pick in SeasonalPick.objects.filter(client=client)}
    suggested, others = [], []
    for row in dates_of_year(client.organization, year):
        if row["day"] < today or (row["key"], row["day"]) in chosen:
            continue
        because = [str(labels[code]) for code in labels if code in row["segments"] & mine]
        (suggested if because else others).append({**row, "because": ", ".join(because)})
    return suggested, others


def pick(membership, client, key, year):
    require_client(membership, client)
    row = next((row for row in dates_of_year(client.organization, year) if row["key"] == key), None)
    if row is None:
        raise NotFound("Date not found.")
    if row["day"] < company_today(client.organization):
        raise DomainError("This date has passed.")
    chosen, created = SeasonalPick.objects.get_or_create(
        client=client, key=key, day=row["day"],
        defaults={"organization": client.organization, "name": row["name"], "source": row["source"],
                  "picked_by": membership.user})
    if created:
        audit(membership, "seasonal.date_chosen", chosen, name=chosen.name, day=chosen.day.isoformat())
    return chosen


def pick_of(membership, client, pk):
    require_client(membership, client)
    chosen = SeasonalPick.objects.filter(client=client, pk=pk).first()
    if chosen is None:
        raise NotFound("Date not found.")
    return chosen


@transaction.atomic
def remove_pick(membership, client, pk):
    """The date leaves the client's list. The tasks already made stay: somebody may be working on them."""
    chosen = pick_of(membership, client, pk)
    audit(membership, "seasonal.date_removed", chosen, name=chosen.name, day=chosen.day.isoformat())
    chosen.delete()


# --- lead times (CAL-009) --------------------------------------------------------------------------------------------


def lead_time_of(organization):
    return SeasonalLeadTime.objects.filter(organization=organization).first() or SeasonalLeadTime(
        organization=organization)


def save_lead_time(membership, given):
    require_capability(membership, Capability.APPROVE_INTERNAL)
    lead = lead_time_of(membership.organization)
    days = []
    for name, _label, _tag in STAGES:
        text = str(given.get(name, "")).strip()
        if not text.isdecimal() or int(text) > MAX_LEAD_DAYS:
            raise DomainError("Enter a number of days from 0 to 365 for each stage.")
        days.append(int(text))
    if [value for value in days if value] != sorted((value for value in days if value), reverse=True):
        raise DomainError("Each stage must be ready on the same day as the one before it, or later.")
    for (name, _label, _tag), value in zip(STAGES, days, strict=True):
        setattr(lead, name, value)
    lead.save()
    audit(membership, "seasonal.lead_time_changed", lead, days=days)


def preparation(organization, day, lead=None):
    """When each stage must be ready for a date. A stage with 0 days is not used."""
    lead = lead or lead_time_of(organization)
    return [
        {"label": label, "tag": tag, "due": day - dt.timedelta(days=getattr(lead, name))}
        for name, label, tag in STAGES if getattr(lead, name)
    ]


@transaction.atomic
def create_tasks(membership, client, pk):
    """One agenda task per stage, for the person to give to the team. Once per date."""
    chosen = pick_of(membership, client, pk)
    chosen = SeasonalPick.objects.select_for_update().get(pk=chosen.pk)
    if chosen.tasks_created_at:
        raise DomainError("The tasks of this date were already created.")
    stages = preparation(client.organization, chosen.day)
    if not stages:
        raise DomainError("No stage has a number of days. Set them in the seasonal dates page.")
    today = company_today(client.organization)
    for stage in stages:
        Task.objects.create(
            organization=client.organization, client=client, tag=stage["tag"], created_by=membership.user,
            title=gettext("{stage}: {date}").format(stage=stage["label"], date=chosen.label),
            due_date=max(stage["due"], today),  # a stage already late is for today
        )
    chosen.tasks_created_at = timezone.now()
    chosen.save(update_fields=["tasks_created_at"])
    audit(membership, "seasonal.tasks_created", chosen, count=len(stages))
    return len(stages)


# --- the agency's own dates ------------------------------------------------------------------------------------------


def add_agency_date(membership, *, name, day, source, segments):
    require_capability(membership, Capability.APPROVE_INTERNAL)
    name, source = (name or "").strip(), (source or "").strip()
    if not name or day is None:
        raise DomainError("Enter the name and the day of the date.")
    if not source:
        raise DomainError("Enter where this date comes from.")
    if len(name) > 120 or len(source) > 200:
        raise DomainError("The text is too long.")
    own = AgencyDate.objects.create(organization=membership.organization, name=name, day=day, source=source,
                                    segments=_clean_segments(segments), created_by=membership.user)
    audit(membership, "seasonal.agency_date_added", own, name=name, day=day.isoformat())
    return own


@transaction.atomic
def delete_agency_date(membership, pk):
    require_capability(membership, Capability.APPROVE_INTERNAL)
    own = AgencyDate.objects.filter(organization=membership.organization, pk=pk).first()
    if own is None:
        raise NotFound("Date not found.")
    own.delete()
    audit(membership, "seasonal.agency_date_deleted", own, name=own.name)
