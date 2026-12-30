"""Pages of a client's strategy: DNA, research, strategy, identity, seasonal dates and the 30-day plan.

A page has one address. Its forms send `action`, and `actions` says which function answers each one. The rules are in
the services; here a refusal becomes a message and what was typed stays on the page.
"""

from django.contrib import messages
from django.http import Http404
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.dateparse import parse_date, parse_time
from django.utils.translation import gettext
from django.utils.translation import gettext_lazy as _
from django.views import View

from apps.accounts.mixins import CapabilityRequiredMixin
from apps.accounts.permissions import Capability, has_capability
from apps.clients.queries import pick, visible_clients
from apps.core.breadcrumbs import crumbs
from apps.core.choices import translated_choices
from apps.core.http import action_error, run_action
from apps.core.timezones import company_today
from apps.production.domain.content import ALLOWED_FORMATS, ContentFormat, Network
from apps.production.forms import team_people

from . import dna, documents, month_plan, research, seasonal, versions
from .models import AgencyDate, ClaimKind, Competitor, ResearchClaim, SeasonalPick, Topic, VersionState
from .seasonal_dates import CHECKED_ON, SEGMENTS

YEARS_AHEAD = 1


def as_date(raw):
    try:
        return parse_date(raw or "")
    except ValueError:
        return None


def as_time(raw):
    try:
        return parse_time(raw or "")
    except ValueError:
        return None


def chosen_year(request, organization):
    """This year or the next one: farther than that nobody plans, and holidays may still change."""
    this_year = company_today(organization).year
    years = [this_year + number for number in range(YEARS_AHEAD + 1)]
    asked = request.POST.get("year") or request.GET.get("year") or ""
    return (int(asked) if asked.isdecimal() and int(asked) in years else this_year), years


class ActionsMixin:
    """POST runs the method named by `action`. A method returns the error text, or "" when it worked."""

    actions = {}

    def post(self, request, *args, **kwargs):
        name = self.actions.get(request.POST.get("action"))
        if name is None:
            raise Http404("Unknown action.")
        return getattr(self, name)()

    def done(self, action, message, **query):
        """For short forms: say what happened and open the page again."""
        run_action(self.request, action, success_message=message)
        address = self.request.path
        kept = "&".join(f"{key}={value}" for key, value in query.items() if value)
        return redirect(f"{address}?{kept}" if kept else address)


class ClientPage(CapabilityRequiredMixin, ActionsMixin, View):
    required_capability = Capability.EDIT_BRIEFING
    template_name = ""
    title = ""

    def dispatch(self, request, *args, **kwargs):
        self.brand = None
        if has_capability(getattr(request, "membership", None), self.required_capability):
            self.brand = pick(visible_clients(request.membership), kwargs["pk"])
            if self.brand is None:
                raise Http404("Client not found.")
        return super().dispatch(request, *args, **kwargs)  # without the capability: sign-in page or 403

    def page(self, status=200, **context):
        membership = self.request.membership
        return render(self.request, self.template_name, {
            "client": self.brand,
            "page_title": self.title,
            "tab": self.request.resolver_match.url_name,
            "can_edit": has_capability(membership, Capability.EDIT_BRIEFING),
            "can_send": has_capability(membership, Capability.APPROVE_INTERNAL),
            "breadcrumbs": crumbs(
                (_("Clients"), reverse("client_list")),
                (self.brand.name, reverse("client_detail", args=[self.brand.pk])), (self.title, None)),
            **context,
        }, status=status)


class DnaView(ClientPage):
    required_capability = Capability.ACCESS_INTERNAL
    template_name = "strategy/dna.html"
    title = "Conceito DNA"

    def get(self, request, pk):
        memory = dna.dna_of(request.membership, self.brand)
        strategy, direction = memory["strategy"], memory["direction"]
        return self.page(
            **memory,
            strategy_rows=text_rows(documents.STRATEGY_FIELDS, strategy.content) if strategy else [],
            identity_limits=text_rows(documents.IDENTITY_BRIEFING, memory["identity"].content)
            if memory["identity"] else [],
            direction_view=direction_view(direction) if direction else None,
        )


class ResearchView(ClientPage):
    template_name = "strategy/research.html"
    title = _("Research")
    actions = {"claim": "add_claim", "competitor": "add_competitor", "delete_claim": "delete_claim",
               "delete_competitor": "delete_competitor"}

    def get(self, request, pk, typed=None, status=200):
        claims = ResearchClaim.objects.filter(client=self.brand).select_related("competitor", "created_by")
        groups = [{"label": label, "claims": [claim for claim in claims if claim.topic == value]}
                  for value, label in Topic.choices]
        return self.page(
            status=status, groups=[group for group in groups if group["claims"]], typed=typed or {},
            competitors=Competitor.objects.filter(client=self.brand), topics=Topic.choices, kinds=ClaimKind.choices,
            today=company_today(self.brand.organization))

    def add_claim(self):
        given = self.request.POST
        error = action_error(lambda: research.add_claim(
            self.request.membership, self.brand, kind=given.get("kind"), topic=given.get("topic"),
            text=given.get("text"), source=given.get("source"), observed_on=as_date(given.get("observed_on")),
            competitor_pk=given.get("competitor") or None))
        if error:
            messages.error(self.request, error)
            return self.get(self.request, self.brand.pk, typed=given, status=400)
        messages.success(self.request, gettext("Recorded."))
        return redirect(self.request.path)

    def add_competitor(self):
        given = self.request.POST
        return self.done(lambda: research.add_competitor(
            self.request.membership, self.brand, name=given.get("name"), url=given.get("url")), "Recorded.")

    def delete_claim(self):
        return self._delete(ResearchClaim)

    def delete_competitor(self):
        return self._delete(Competitor)

    def _delete(self, model):
        row = pick(model.objects.filter(client=self.brand), self.request.POST.get("row"))
        if row is None:
            raise Http404("Record not found.")
        return self.done(lambda: research.delete(self.request.membership, self.brand, model, row.pk), "Deleted.")


# --- strategy and identity -------------------------------------------------------------------------------------------


def text_rows(fields, content):
    return [{"key": key, "label": label, "text": content.get(key, "")} for key, label in fields]


def direction_view(direction):
    return {
        "name": direction.get("name", ""),
        "rows": [{"label": label, "text": direction.get(key, "")} for key, label in documents.DIRECTION_FIELDS
                 if key != "name"],
        "links": [{"label": label, "url": direction[key]} for key, label in documents.DIRECTION_LINKS
                  if direction.get(key)],
        "swatches": documents.swatches(direction),
    }


def reading(document, content):
    """The version in words, for the team's page and for the client's."""
    if document is documents.STRATEGY:
        return {"rows": text_rows(documents.STRATEGY_FIELDS, content), "pillars": content.get("pillars", [])}
    verdicts, checked = dict(documents.VERDICTS), content.get("audit", {})
    return {
        "rows": text_rows(documents.IDENTITY_BRIEFING + documents.IDENTITY_DIAGNOSIS, content),
        "audit": [
            {"label": label, "verdict": verdicts[checked[key]["verdict"]], "note": checked[key]["note"],
             "is_problem": checked[key]["verdict"] == "problem"}
            for key, label in documents.AUDIT_POINTS if key in checked
        ],
        "recommendation": dict(documents.RECOMMENDATIONS).get(content.get("recommendation"), ""),
        "reason": content.get("reason", ""),
        "directions": [direction_view(direction) for direction in content.get("directions", [])],
    }


class DocumentPage(ClientPage):
    """One page per document: the version asked for, or the last one. A draft shows as a form."""

    document = None
    actions = {"start": "start", "save": "save", "send": "send", "record": "record"}

    def _shown(self):
        rows = list(versions.versions_of(self.request.membership, self.brand, self.document))
        asked = self.request.POST.get("version") or self.request.GET.get("version")
        if not asked:
            return rows, (rows[0] if rows else None)
        shown = next((row for row in rows if asked in (str(row.number), str(row.pk))), None)
        if shown is None:
            raise Http404("Version not found.")
        return rows, shown

    def get(self, request, pk, typed=None, status=200):
        rows, shown = self._shown()
        editing = shown is not None and shown.state == VersionState.DRAFT
        context = {}
        if editing:
            context = self.form_fields(typed if typed is not None else self.as_typed(shown.content))
        elif shown:
            context = {"reading": reading(self.document, shown.content)}
        return self.page(
            status=status, versions=rows, shown=shown, editing=editing,
            revision=typed.get("revision") if typed is not None else (shown.revision if shown else 0),
            waiting=bool(shown and shown.state == VersionState.SENT and shown == next(
                (row for row in rows if row.state != VersionState.DRAFT), None)),
            has_draft=bool(rows and rows[0].state == VersionState.DRAFT), **context)

    def _one(self):
        _rows, shown = self._shown()
        if shown is None:
            raise Http404("Version not found.")
        return shown

    def start(self):
        return self.done(lambda: versions.start(self.request.membership, self.brand, self.document), "Draft started.")

    def save(self, then_send=False):
        shown, given = self._one(), self.request.POST
        error = action_error(lambda: versions.save(
            self.request.membership, self.brand, self.document, shown.pk, given, given.get("revision")))
        if error:
            messages.error(self.request, error)
            return self.get(self.request, self.brand.pk, typed=given, status=400)
        if not then_send:
            messages.success(self.request, gettext("Draft saved."))
            return redirect(self.request.path)
        return self.done(lambda: versions.send(self.request.membership, self.brand, self.document, shown.pk),
                         "Sent to the client portal.")

    def send(self):
        """What is on the screen is what goes: it is saved first."""
        return self.save(then_send=True)

    def record(self):
        shown, given = self._one(), self.request.POST
        return self.done(lambda: versions.record_answer(
            self.request.membership, self.brand, self.document, shown.pk, approve=given.get("answer") == "approve",
            name=given.get("name"), evidence=given.get("evidence"), comment=given.get("comment"),
            direction=given.get("direction")), "Answer recorded.")


class StrategyView(DocumentPage):
    template_name = "strategy/strategy.html"
    title = _("Strategy")
    document = documents.STRATEGY

    def as_typed(self, content):
        return {**content, "pillars": documents.pillars_as_text(content.get("pillars", []))}

    def form_fields(self, typed):
        return {"fields": text_rows(documents.STRATEGY_FIELDS, typed), "pillars_text": typed.get("pillars", "")}


class IdentityView(DocumentPage):
    template_name = "strategy/identity.html"
    title = _("Visual identity")
    document = documents.IDENTITY

    def as_typed(self, content):
        typed = {**content}
        for key, row in content.get("audit", {}).items():
            typed[f"audit_{key}"], typed[f"audit_{key}_note"] = row["verdict"], row["note"]
        for number, direction in enumerate(content.get("directions", []), start=1):
            typed.update({f"direction{number}_{key}": text for key, text in direction.items()})
        return typed

    def form_fields(self, typed):
        return {
            "briefing_fields": text_rows(documents.IDENTITY_BRIEFING, typed),
            "diagnosis_fields": text_rows(documents.IDENTITY_DIAGNOSIS, typed),
            "audit_fields": [
                {"key": key, "label": label, "verdict": typed.get(f"audit_{key}", ""),
                 "note": typed.get(f"audit_{key}_note", "")} for key, label in documents.AUDIT_POINTS],
            "verdicts": documents.VERDICTS,
            "recommendations": documents.RECOMMENDATIONS,
            "recommendation": typed.get("recommendation", ""),
            "reason": typed.get("reason", ""),
            "direction_forms": [
                {"number": number,
                 "is_open": bool(typed.get(f"direction{number}_name") or typed.get(f"direction{number}_rationale")),
                 "fields": [{"key": f"direction{number}_{key}", "label": label, "is_name": key == "name",
                             "text": typed.get(f"direction{number}_{key}", "")}
                            for key, label in documents.DIRECTION_FIELDS],
                 "links": [{"key": f"direction{number}_{key}", "label": label,
                            "text": typed.get(f"direction{number}_{key}", "")}
                           for key, label in documents.DIRECTION_LINKS]}
                for number in range(1, documents.MAX_DIRECTIONS + 1)],
        }


# --- seasonal dates --------------------------------------------------------------------------------------------------


class ClientSeasonalView(ClientPage):
    template_name = "strategy/client_seasonal.html"
    title = _("Seasonal dates")
    actions = {"segments": "save_segments", "pick": "pick_date", "remove": "remove_date", "tasks": "create_tasks"}

    def get(self, request, pk):
        organization = self.brand.organization
        year, years = chosen_year(request, organization)
        suggested, others = seasonal.suggestions(self.brand, year)
        lead = seasonal.lead_time_of(organization)
        mine = seasonal.segments_of(self.brand)
        picks = [{"pick": row, "stages": seasonal.preparation(organization, row.day, lead)}
                 for row in SeasonalPick.objects.filter(client=self.brand, day__gte=company_today(organization))]
        return self.page(
            year=year, years=years, suggested=suggested, others=others, picks=picks,
            segments=[{"code": code, "label": label, "checked": code in mine} for code, label in SEGMENTS],
            has_segments=bool(mine))

    def _year(self):
        return chosen_year(self.request, self.brand.organization)[0]

    def save_segments(self):
        codes = self.request.POST.getlist("segment")
        return self.done(lambda: seasonal.save_segments(self.request.membership, self.brand, codes), "Saved.",
                         year=self._year())

    def pick_date(self):
        key, year = self.request.POST.get("key", ""), self._year()
        return self.done(lambda: seasonal.pick(self.request.membership, self.brand, key, year), "Date chosen.",
                         year=year)

    def _picked(self):
        chosen = pick(SeasonalPick.objects.filter(client=self.brand), self.request.POST.get("row"))
        if chosen is None:
            raise Http404("Date not found.")
        return chosen.pk

    def remove_date(self):
        chosen = self._picked()
        return self.done(lambda: seasonal.remove_pick(self.request.membership, self.brand, chosen),
                         "Date removed. The tasks already created stay in the agenda.", year=self._year())

    def create_tasks(self):
        chosen = self._picked()
        return self.done(lambda: seasonal.create_tasks(self.request.membership, self.brand, chosen),
                         "Tasks created in the agenda.", year=self._year())


class SeasonalDatesView(CapabilityRequiredMixin, ActionsMixin, View):
    """The agency's page: every date with its source, the lead times and the agency's own dates."""

    required_capability = Capability.EDIT_BRIEFING
    template_name = "strategy/seasonal_dates.html"
    actions = {"lead": "save_lead", "add": "add_date", "delete": "delete_date"}

    def get(self, request, typed=None, status=200):
        organization = request.membership.organization
        year, years = chosen_year(request, organization)
        lead = seasonal.lead_time_of(organization)
        labels = dict(SEGMENTS)
        rows = [{**row, "for": ", ".join(str(labels[code]) for code in labels if code in row["segments"])}
                for row in seasonal.dates_of_year(organization, year)]
        return render(request, self.template_name, {
            "rows": rows, "year": year, "years": years, "checked_on": CHECKED_ON, "segments": SEGMENTS,
            "stages": [{"name": name, "label": label, "days": getattr(lead, name)}
                       for name, label, _tag in seasonal.STAGES],
            "max_days": seasonal.MAX_LEAD_DAYS, "typed": typed or {},
            "typed_segments": typed.getlist("segment") if typed else [],
            "can_change": has_capability(request.membership, Capability.APPROVE_INTERNAL),
            "breadcrumbs": crumbs((_("Agenda"), reverse("content_calendar")), (_("Seasonal dates"), None)),
        }, status=status)

    def save_lead(self):
        return self.done(lambda: seasonal.save_lead_time(self.request.membership, self.request.POST), "Saved.")

    def add_date(self):
        given = self.request.POST
        error = action_error(lambda: seasonal.add_agency_date(
            self.request.membership, name=given.get("name"), day=as_date(given.get("day")),
            source=given.get("source"), segments=given.getlist("segment")))
        if error:
            messages.error(self.request, error)
            return self.get(self.request, typed=given, status=400)
        messages.success(self.request, gettext("Recorded."))
        return redirect("seasonal_dates")

    def delete_date(self):
        own = pick(AgencyDate.objects.filter(organization=self.request.membership.organization),
                   self.request.POST.get("row"))
        run_action(self.request, lambda: seasonal.delete_agency_date(
            self.request.membership, own.pk if own else None), success_message="Deleted.")
        return redirect("seasonal_dates")


# --- the 30-day plan -------------------------------------------------------------------------------------------------


class MonthPlanView(ClientPage):
    template_name = "strategy/month_plan.html"
    title = _("30-day plan")
    actions = {"create": "create", "save": "save", "approve": "approve", "discard": "discard"}

    def get(self, request, pk, typed=None, status=200):
        plan = month_plan.current(self.brand)
        organization = self.brand.organization
        labels = dict(translated_choices(ContentFormat))
        ticked = set(typed.getlist("formats")) if typed is not None and not plan else set()
        return self.page(
            status=status, plan=plan, rows=self._rows(plan, typed) if plan else [],
            load=month_plan.load_of(plan) if plan else None, typed=typed or {},
            networks=[Network(code).label for code in plan.network_formats] if plan else [],
            strategy=versions.approved(self.brand, documents.STRATEGY), today=company_today(organization),
            team=team_people(organization).order_by("first_name", "email"),
            format_groups=[
                {"label": network.label, "formats": [
                    {"value": f"{network.value}:{item.value}", "label": labels[item.value],
                     "checked": f"{network.value}:{item.value}" in ticked}
                    for item in ContentFormat if item in ALLOWED_FORMATS[network]]}
                for network in Network])

    @staticmethod
    def _rows(plan, typed):
        if typed is None:
            return plan.rows
        return [{**row, "day": typed.get(f"day{number}", row["day"]), "title": typed.get(f"title{number}", ""),
                 "keep": bool(typed.get(f"keep{number}"))} for number, row in enumerate(plan.rows)]

    def _again(self, action, message):
        """A refusal keeps on the page everything that was typed."""
        error = action_error(action)
        if error:
            messages.error(self.request, error)
            return self.get(self.request, self.brand.pk, typed=self.request.POST, status=400)
        messages.success(self.request, gettext(message))
        return None

    def _plan(self):
        plan = month_plan.current(self.brand)
        if plan is None or str(plan.pk) != self.request.POST.get("plan"):
            raise Http404("Plan not found.")
        return plan

    def create(self):
        given = self.request.POST
        return self._again(lambda: month_plan.create(
            self.request.membership, self.brand, starts_on=as_date(given.get("starts_on")),
            post_time=as_time(given.get("post_time")), per_week=given.get("per_week", ""),
            formats=given.getlist("formats"), assignee_pk=self._assignee(given.get("assignee"))),
            "Draft plan ready. Review it before you approve.") or redirect(self.request.path)

    def _assignee(self, raw):
        person = pick(team_people(self.brand.organization), raw)
        return person.pk if person else None

    def save(self):
        plan = self._plan()
        return self._again(lambda: month_plan.save(self.request.membership, self.brand, plan.pk, self.request.POST),
                           "Draft saved.") or redirect(self.request.path)

    def discard(self):
        plan = self._plan()
        return self.done(lambda: month_plan.discard(self.request.membership, self.brand, plan.pk), "Plan discarded.")

    def approve(self):
        plan = self._plan()
        return self._again(lambda: month_plan.approve(
            self.request.membership, self.brand, plan.pk, self.request.POST),
            "Plan approved. The posts are drafts on the board and on the calendar.") or redirect(
                f"{reverse('content_calendar')}?client={self.brand.pk}&month={plan.starts_on:%Y-%m}")
