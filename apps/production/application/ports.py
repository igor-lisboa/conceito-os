"""Ports: what the application needs from the outside world, written as interfaces.

Adapters implement these (production/adapters/ and core/audit.py). Tests use
in-memory fakes (production/tests/fakes.py). The application code never imports
Django.
"""

from typing import Protocol

from apps.production.domain.board import ColumnRef
from apps.production.domain.content import ClientApprovalPolicy, Content


class ContentRepository(Protocol):
    """Port: how the application loads and saves content. The database adapter implements it."""
    def get(self, organization_id: int, content_id: int) -> Content | None:
        """Load a piece of content, or None if it does not exist in this organization."""

    def save(self, content: Content) -> None:
        """Insert or update. Sets `content.id` on the first save."""

    def mark_deleted(self, organization_id: int, content_id: int, *, when, deleted_by_user_id=None) -> None:
        """Soft delete: the row is kept and hidden from every screen (DAT-007), with who deleted it (D-137)."""

    def restore(self, organization_id: int, content_id: int) -> bool:
        """Undo a soft delete (D-137). False when no deleted piece has this id in this organization."""

    def client_approval_rule(self, organization_id: int, client_id: int) -> bool | None:
        """Whether the client needs approval. None if the client is not in this organization."""

    def client_approval_policy(self, organization_id: int, client_id: int) -> ClientApprovalPolicy | None:
        """The client's approval rule and how many end-client people can approve now (PRO-007).
        None if the client is not in this organization or is archived."""

    def client_accounts(self, organization_id: int, client_id: int) -> dict:
        """{network code: [ids of the accounts in use]} of this client (PRO-061)."""
        ...

    def campaign_belongs_to_client(self, organization_id: int, client_id: int, campaign_id: int) -> bool:
        """True if this campaign exists, is not deleted, and belongs to this client of this organization."""

    def is_internal_member(self, organization_id: int, user_id: int) -> bool:
        """True if the user is a member of the organization and not a client end-user."""

    def record_view(self, organization_id: int, content_id, viewer_user_id) -> None:
        """Append one view of the current version by a client person (POR-027)."""

    def board_column(self, organization_id: int, column_id) -> ColumnRef | None:
        """The column of this organization with this id (archived ones included, flagged), or None."""

    def client_people(self, organization_id: int, client_id: int) -> dict:
        """The end-client people with access to this client, as {str(user id): user id} (PRO-039)."""


class TaskDates(Protocol):
    """Port: moves the planned date of linked tasks when a piece's date changes."""
    def follow_planned_date(
        self, organization_id: int, content_id: int, *, previous, current
    ) -> int:
        """Move the open tasks of this piece that were due on the old planned day to the new
        one (CAL-003). Returns how many tasks moved."""

    def open_tasks(self, organization_id: int, content_id: int) -> list:
        """(client, person it was given to, person who wrote it) of each open task of this piece. Any may be None."""

    def cancel_open_for_content(self, organization_id: int, content_id: int, *, details: dict, when) -> int:
        """Cancel the open tasks of a deleted piece, keeping the facts of the deletion. Returns how many."""


class Notifier(Protocol):
    """Port: sends notifications about content events."""
    def notify(
        self,
        *,
        kind: str,
        organization_id: int,
        client_id: int,
        content_id: int,
        title: str,
        assignee_ids: list,
        actor_user_id: int | None,
        event_key: str,
        extra: dict | None = None,
        exclude_user_ids=(),
    ) -> list:
        """Tell the people who must know about a content event. Repeated calls with the
        same event_key create nothing new. People in exclude_user_ids are never told."""


class AuditLog(Protocol):
    """Port: records audit events for content changes."""
    def record(
        self,
        *,
        organization_id: int,
        actor_user_id: int | None,
        action: str,
        entity_type: str,
        entity_id: int,
        metadata: dict,
    ) -> None:
        """Append one audit event."""
