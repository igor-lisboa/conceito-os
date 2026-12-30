"""The client's briefing: draft, send, and what the team reads (DLV-203; ONB-005, ONB-009, ONB-020; D-200)."""

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Q
from django.urls import reverse
from django.utils import translation
from django.utils.translation import gettext

from apps.accounts.models import Membership
from apps.accounts.permissions import Capability, require_capability
from apps.accounts.roles import Role
from apps.clients.queries import visible_clients
from apps.core.audit import record_event
from apps.core.exceptions import DomainError, NotFound
from apps.core.timezones import company_today
from apps.notifications.adapters import DEFAULT_EMAIL_LANGUAGE, DjangoNotifier
from apps.tasks.models import Task, TaskTag

from .briefing_questions import MANY, ONE, QUESTIONS, SECTIONS, TEXT, is_asked, visible_questions
from .models import Briefing, BriefingVersion

ANSWER_MAX_LENGTH = 2000
SENT = "briefing.sent"


class MissingAnswers(DomainError):
    """Sent with required questions open. The draft was saved; `keys` says what is missing."""

    def __init__(self, keys):
        super().__init__("Some answers are missing. Your draft was saved.")
        self.keys = keys


def clean_answers(given):
    """Only known questions, known options and texts that fit. A question that is not asked keeps no answer."""
    answers = {}
    for question in QUESTIONS:  # in order: a question depends only on earlier ones
        if not is_asked(question, answers):
            continue
        value = given.get(question.key)
        options = [code for code, _label in question.options]
        if question.kind == TEXT:
            value = str(value or "").strip()
            if len(value) > ANSWER_MAX_LENGTH:
                raise DomainError("One of the answers is too long: 2000 characters at most.")
        elif question.kind == ONE:
            value = value if value in options else ""
        else:
            value = [code for code in options if code in (value or [])]
        if value:
            answers[question.key] = value
    return answers


def missing(answers):
    return [q.key for q in visible_questions(answers) if q.required and not answers.get(q.key)]


def _own_client(membership, client):
    require_capability(membership, Capability.ACCESS_PORTAL)
    if not visible_clients(membership).filter(pk=client.pk).exists():
        raise NotFound("Client not found.")


@transaction.atomic
def _write(membership, client, answers, revision):
    Briefing.objects.get_or_create(client=client, defaults={"organization": membership.organization})
    briefing = Briefing.objects.select_for_update().get(client=client)
    if str(briefing.revision) != str(revision):
        raise DomainError(
            "Someone else changed this briefing while you were writing. Copy your text and open the page again."
        )
    briefing.answers = answers
    briefing.revision += 1
    briefing.save(update_fields=["answers", "revision", "updated_at"])
    return briefing


def save_draft(membership, client, given, revision):
    """The client's people keep what they wrote. The team is not told and does not see it."""
    _own_client(membership, client)
    return _write(membership, client, clean_answers(given), revision)


def send(membership, client, given, revision):
    """Send to the agency: a new version, a message to who takes care of the client, and one task the first time."""
    _own_client(membership, client)
    answers = clean_answers(given)
    last = BriefingVersion.objects.filter(briefing__client=client).first()
    if last is not None and last.answers == answers:
        raise DomainError("Nothing changed since the last time you sent it.")
    # Written on its own: a briefing that cannot be sent yet never loses what was typed.
    briefing = _write(membership, client, answers, revision)
    open_questions = missing(answers)
    if open_questions:
        raise MissingAnswers(open_questions)
    return _record_version(membership, client, briefing)


@transaction.atomic
def _record_version(membership, client, briefing):
    briefing = Briefing.objects.select_for_update().get(pk=briefing.pk)
    last = briefing.versions.first()
    version = BriefingVersion.objects.create(
        organization=client.organization, briefing=briefing, number=last.number + 1 if last else 1,
        answers=briefing.answers, sent_by=membership.user,
    )
    record_event(
        organization=client.organization, actor=membership.user, action=SENT, entity=briefing,
        metadata={"version": version.number},
    )
    if version.number == 1:
        _create_diagnosis_task(membership, client)
    _tell_the_team(membership, client, version)
    return version


def _create_diagnosis_task(membership, client):
    """ONB-009. Due today, so it shows in the agenda: nobody has set another day. The team assigns it."""
    with translation.override(DEFAULT_EMAIL_LANGUAGE):
        title = gettext("Read the briefing and write the diagnosis")
    Task.objects.create(
        organization=client.organization, client=client, title=title, tag=TaskTag.PLANNING,
        due_date=company_today(client.organization), created_by=membership.user,
    )


def _tell_the_team(membership, client, version):
    people = Membership.objects.filter(organization=client.organization).filter(
        Q(role=Role.OWNER.value)
        | Q(role=Role.ACCOUNT_MANAGER.value, client_accesses__client=client,
            client_accesses__deleted_at__isnull=True)
    )
    DjangoNotifier().notify_users(
        users=get_user_model().objects.filter(pk__in=people.values("user_id")),
        kind="briefing_sent",
        organization_id=client.organization_id,
        title=client.name,
        actor_user_id=membership.user_id,
        event_key=f"briefing_sent:{version.pk}",
        url=reverse("client_answers", args=[client.pk]),
    )


def versions_for_team(membership, client):
    """What the client sent, newest first. Never the draft."""
    require_capability(membership, Capability.ACCESS_INTERNAL)
    if not visible_clients(membership).filter(pk=client.pk).exists():
        raise NotFound("Client not found.")
    return BriefingVersion.objects.filter(briefing__client=client).select_related("sent_by")


def answers_to_read(answers):
    """The asked questions with their answers in words, by section. An open one shows as None."""
    sections = []
    for key, label, questions in SECTIONS:
        rows = []
        for question in questions:
            if not is_asked(question, answers):
                continue
            value = answers.get(question.key)
            labels = dict(question.options)
            if question.kind == ONE and value:
                value = labels.get(value, value)
            elif question.kind == MANY and value:
                value = ", ".join(str(labels.get(code, code)) for code in value)
            rows.append({"label": question.label, "value": value or None})
        sections.append({"key": key, "label": label, "rows": rows})
    return sections
