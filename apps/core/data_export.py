"""A copy of one person's data, as JSON (SEC-009, D-101, DLV-095).

- A signed-in person exports their own data; an owner exports it for anyone in the company, removed people included.
- Only one company's data is in the file: another company the person belongs to exports its own.
- What other people wrote, or who they are, is never in it: records are listed by what this person did.
- Every export is audited, without the exported data.
"""

from django.db.models import Case, F, Q, TextField, Value, When

from apps.accounts.admin_view import is_saved_membership
from apps.accounts.permissions import Capability, require_capability
from apps.accounts.roles import Role
from apps.clients.models import CampaignMessage, ClientAccess
from apps.emails.models import Email, EmailOpen
from apps.notifications.models import Notification, NotificationPreference
from apps.portal.models import ClientChatMessage
from apps.production.models import Approval, ApprovalView, Comment, ContentItem, ContentVersion
from apps.production.queries import CLIENT_READS
from apps.reports.models import MetricEntry
from apps.tasks.models import Task

from .audit import record_event
from .exceptions import DomainError
from .models import AuditEvent

DATA_EXPORTED = "person.data_exported"


def export_own_data(user, membership):
    """The person's own copy. A platform administrator with no company gets the account only."""
    data = {"account": _account(user)}
    if membership is not None and is_saved_membership(membership):
        data.update(_company_data(membership))
        _audit(membership, membership, own=True)
    return data


def export_member_data(actor, target):
    """An owner's copy of one person's data, to answer that person's request."""
    require_capability(actor, Capability.MANAGE_TEAM)
    if target.organization_id != actor.organization_id:
        raise DomainError("This membership belongs to another organization.")
    data = {"account": _account(target.user), **_company_data(target)}
    _audit(actor, target, own=False)
    return data


def _audit(actor, target, *, own):
    record_event(
        organization=actor.organization, actor=actor.user, action=DATA_EXPORTED, entity=target,
        metadata={"own": own},
    )


def _account(user):
    return {
        "name": user.get_full_name(), "email": user.email, "language": user.language, "time_zone": user.timezone,
        "created": user.date_joined, "last_sign_in": user.last_login,
    }


def _company_data(membership):
    user, organization = membership.user, membership.organization
    mine = {"organization": organization}
    title = F("content__title")
    if membership.role == Role.CLIENT.value:  # not the title of a post the team is still working on (POR-029)
        title = Case(When(content__state__in=CLIENT_READS, then=title), default=Value(""), output_field=TextField())
    return {
        "company": organization.name,
        "profile": {
            "role": membership.role, "member_since": membership.created_at, "access_removed": membership.deleted_at,
            "job_title": membership.job_title, "phone": membership.phone,
            "birthday_day": membership.birthday_day, "birthday_month": membership.birthday_month,
            "responsibilities": membership.responsibilities, "notes": membership.notes,
        },
        "clients": _rows(
            ClientAccess.all_objects.filter(membership=membership), client="client__name", removed="deleted_at",
        ),
        "comments_and_post_chat": _rows(
            Comment.all_objects.filter(author=user, **mine).annotate(post_title=title),
            post="post_title", kind="kind", text="body", sent="created_at", edited="edited_at",
            deleted="deleted_at",
        ),
        "client_chat": _rows(
            ClientChatMessage.all_objects.filter(author=user, **mine),
            client="client__name", text="body", sent="created_at", edited="edited_at", deleted="deleted_at",
        ),
        "campaign_chat": _rows(
            CampaignMessage.all_objects.filter(author=user, **mine),
            campaign="campaign__name", text="body", sent="created_at", edited="edited_at", deleted="deleted_at",
        ),
        "decisions": _rows(
            # An approval the team recorded in this person's name carries the team's words, not theirs.
            Approval.objects.filter(actor=user, **mine).annotate(own_words=Case(
                When(Q(recorded_by__isnull=False) & ~Q(recorded_by=user), then=Value("")), default=F("comment"),
                output_field=TextField(),
            )),
            post="version__title", version="version__number", stage="stage", decision="decision", comment="own_words",
            method="method", ip_address="ip_address", device="user_agent", at="created_at",
        ),
        "posts_opened_for_approval": _rows(
            ApprovalView.objects.filter(viewer=user, **mine),
            post="version__title", version="version__number", at="created_at",
        ),
        "posts_assigned": _rows(
            ContentItem.all_objects.filter(assignees=user, **mine), title="title", created="created_at",
        ),
        "post_versions_written": _rows(
            ContentVersion.objects.filter(created_by=user, **mine),
            post="content__title", version="number", caption="caption", at="created_at",
        ),
        "tasks": _rows(
            Task.all_objects.filter(owner=user, **mine),
            title="title", notes="notes", due="due_date", deadline="deadline", done="done_at", deleted="deleted_at",
        ),
        "metrics_entered": _rows(
            MetricEntry.objects.filter(created_by=user, **mine),
            client="client__name", platform="platform", metric="metric", month="month", changed="updated_at",
        ),
        # Only the kind: the text of a notification names other people.
        "notifications": _rows(
            Notification.objects.filter(recipient=user, **mine), kind="kind", at="created_at", read="read_at",
        ),
        # Same rule: the kind and the dates, not the text.
        "emails_received": _rows(
            Email.objects.filter(recipient=user, **mine), kind="kind", result="status", at="created_at",
        ),
        "emails_opened": _rows(
            EmailOpen.objects.filter(email__recipient=user, email__organization=organization),
            kind="email__kind", ip_address="address", device="device", at="at",
        ),
        "notification_choices": _rows(
            NotificationPreference.objects.filter(user=user),
            kind="kind", in_app="inbox_enabled", email="email_enabled",
        ),
        # Details stay out: they can name other people.
        "activity_log": _rows(
            AuditEvent.objects.filter(actor=user, **mine), action="action", record="entity_type", at="created_at",
        ),
    }


def _rows(queryset, **fields):
    """[{label: value}] with the labels given, oldest first."""
    order = next((path for path in ("created_at", "at", "id") if path in fields.values()), "pk")
    names = list(fields)
    return [dict(zip(names, row, strict=True)) for row in queryset.order_by(order).values_list(*fields.values())]
