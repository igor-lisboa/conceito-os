"""Tasks: small follow-ups for a client or a piece, with an owner and a due date (TD-06)."""

from django.conf import settings
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext
from django.utils.translation import gettext_lazy as _

from apps.core.models import SoftDeleteModel


class TaskTag(models.TextChoices):
    """The six fixed agenda tags (CAL-023, D-72). The agency cannot add, rename or remove them."""

    PLANNING = "planning", _("Planning")
    ART = "art", _("Art")
    CAPTURE = "capture", _("Capture")
    EDITING = "editing", _("Editing")
    APPROVAL = "approval", _("Approval")
    SCHEDULING = "scheduling", _("Scheduling")


class Task(SoftDeleteModel):
    """A task. Deleting it is a soft delete (D-137, answer 13A): `deleted_at` and `deleted_by` keep the record.
    It is hidden from every list, the calendar, counts and search; owners and managers can restore it."""

    organization = models.ForeignKey("accounts.Organization", on_delete=models.CASCADE, related_name="+")
    client = models.ForeignKey(
        "clients.Client", null=True, blank=True, on_delete=models.CASCADE, related_name="tasks"
    )
    # PRO-057 (PROPOSAL, Claude's call): deleting a post keeps its tasks in the agenda, unlinked.
    content = models.ForeignKey(
        "production.ContentItem", null=True, blank=True, on_delete=models.SET_NULL, related_name="tasks"
    )
    title = models.CharField(max_length=160)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="tasks"
    )
    # D-134: the expected date is due_date (required on create, G-105). The deadline is optional and not before it.
    due_date = models.DateField(null=True, blank=True)
    deadline = models.DateField(null=True, blank=True)
    # UXC-58, UXC-45: a task can belong to a boost or to an X-ray action item of its client.
    boost = models.ForeignKey(
        "boosts.Boost", null=True, blank=True, on_delete=models.SET_NULL, related_name="tasks"
    )
    xray_item = models.ForeignKey(
        "clients.XrayActionItem", null=True, blank=True, on_delete=models.SET_NULL, related_name="tasks"
    )
    # UXC-15, D-131: a task can belong to a lead. Only people with CRM access see such a task (CRM-004, PROPOSAL).
    lead = models.ForeignKey("crm.Lead", null=True, blank=True, on_delete=models.SET_NULL, related_name="tasks")
    # Agenda fields (CAL-021, CAL-023). Tasks from before the agenda have no tag (CAL-028).
    tag = models.CharField(max_length=20, choices=TaskTag.choices, blank=True, default="")
    notes = models.TextField(blank=True, default="")
    done_at = models.DateTimeField(null=True, blank=True)
    # Canceled (decided 2026-12-23, by Igor): an open task whose post was deleted. The reason keeps the
    # details we had: a code and the facts (post title, client, planned date, state, who and when).
    canceled_at = models.DateTimeField(null=True, blank=True)
    cancel_reason = models.CharField(max_length=40, blank=True, default="")
    cancel_details = models.JSONField(default=dict, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+"
    )
    deleted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+", editable=False,
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["done_at", "due_date", "id"]

    def __str__(self):
        return self.title

    @property
    def is_done(self):
        return self.done_at is not None

    @property
    def is_canceled(self):
        return self.canceled_at is not None

    @property
    def is_open(self):
        return self.done_at is None and self.canceled_at is None

    def cancel_facts(self):
        """The facts kept when the task was canceled, as (label, value) rows for the page (Igor, 2026-12-23).

        Labels are translated here, at the web edge; the stored values stay as the domain wrote them.
        """
        from django.contrib.auth import get_user_model

        from apps.production.domain.content import ContentFormat, Network
        from apps.production.domain.states import ContentState
        from apps.production.models import formats_as_text

        details = self.cancel_details or {}

        def label_of(enum, value):
            try:
                return gettext(enum(value).label)
            except ValueError:
                return value or ""

        deleted_by = ""
        if details.get("deleted_by_user_id"):
            user = get_user_model().objects.filter(pk=details["deleted_by_user_id"]).first()
            deleted_by = (user.get_full_name() or user.username) if user else ""
        rows = [
            (_("Post"), details.get("post_title")),
            (_("Client"), details.get("client_name")),
            (_("Planned for"), details.get("planned_for")),
            (_("Networks"), ", ".join(label_of(Network, value) for value in details.get("networks", []))),
            (_("Format"), formats_as_text(details.get("network_formats") or {})
                or label_of(ContentFormat, details.get("content_format"))),
            (_("State when deleted"), label_of(ContentState, details.get("state"))),
            (_("Versions"), details.get("versions")),
            (_("Approvals"), details.get("approvals")),
            (_("Deleted by"), deleted_by),
            (_("Deleted at"), details.get("deleted_at")),
        ]
        return [(label, value) for label, value in rows if value not in (None, "", [])]

    def soft_delete(self, *, by_user_id, when):
        """Hide the task from every screen and keep it (D-137). The caller writes the audit event."""
        self.deleted_at = when
        self.deleted_by_id = by_user_id
        self.save(update_fields=["deleted_at", "deleted_by"])

    def restore(self):
        """Make a deleted task live again, in the state it had. Canceled tasks stay canceled (D-137)."""
        self.deleted_at = None
        self.deleted_by_id = None
        self.save(update_fields=["deleted_at", "deleted_by"])

    def mark_done(self, done=True):
        if self.is_canceled:
            raise ValueError("A canceled task cannot be marked done.")
        self.done_at = timezone.now() if done else None
        self.save(update_fields=["done_at"])

    def cancel(self, *, reason, details):
        """Cancel an open task, keeping why (reason code) and the facts we had (details)."""
        self.canceled_at = timezone.now()
        self.cancel_reason = reason
        self.cancel_details = details
        self.save(update_fields=["canceled_at", "cancel_reason", "cancel_details"])
