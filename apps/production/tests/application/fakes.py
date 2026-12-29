"""In-memory replacements for the ports. They behave like the real adapters
for the purposes of the application tests, and they keep no database state."""

import contextlib
import uuid
from datetime import UTC, datetime

from apps.accounts.roles import Role
from apps.core.actor import Actor
from apps.production.application.content_service import ContentService
from apps.production.domain.content import ClientApprovalPolicy, ContentFormat, Network

NOW = datetime(2026, 11, 1, 12, 0, tzinfo=UTC)


class InMemoryContentRepository:
    def __init__(self):
        self.rows = {}
        self.client_rules = {}  # (organization_id, client_id) -> approval required
        self.internal_members = set()  # (organization_id, user_id)
        self.columns = {}  # (organization_id, column_id) -> ColumnRef
        self.views = []
        self.client_people_ids = []  # (organization_id, user_id) of the client's people

    def get(self, organization_id, content_id):
        content = self.rows.get(content_id)
        if content is None or content.organization_id != organization_id:
            return None
        return content

    def save(self, content):
        if content.id is None:
            content.id = uuid.uuid4()
        self.rows[content.id] = content

    def client_approval_rule(self, organization_id, client_id):
        return self.client_rules.get((organization_id, client_id))

    def client_approval_policy(self, organization_id, client_id):
        if (organization_id, client_id) not in self.client_rules:
            return None
        return getattr(self, "policies", {}).get((organization_id, client_id), ClientApprovalPolicy(contacts=1))

    def client_accounts(self, organization_id, client_id):
        return getattr(self, "accounts", {})

    def campaign_belongs_to_client(self, organization_id, client_id, campaign_id):
        return getattr(self, "campaigns", {}).get(campaign_id) == (organization_id, client_id)

    def record_view(self, organization_id, content_id, viewer_user_id):
        self.views.append((organization_id, content_id, viewer_user_id))

    def board_column(self, organization_id, column_id):
        return self.columns.get((organization_id, column_id))

    def client_people(self, organization_id, client_id):
        return {str(user): user for org, user in self.client_people_ids if org == organization_id}

    def is_internal_member(self, organization_id, user_id):
        return (organization_id, user_id) in self.internal_members


class RecordingNotifier:
    def __init__(self):
        self.calls = []
        self.assigned = []

    def notify(self, **call):
        self.calls.append(call)
        return []

    def notify_assigned(self, **call):
        self.assigned.append(call)
        return []

    def kinds(self):
        return [call["kind"] for call in self.calls]


class RecordingAuditLog:
    def __init__(self):
        self.events = []

    def record(self, **event):
        self.events.append(event)

    def actions(self):
        return [event["action"] for event in self.events]


def actor(role, user_id, *, organization_id=1, client_ids=(), sees_all=False):
    return Actor(
        user_id=user_id,
        organization_id=organization_id,
        role=role.value,
        sees_all_clients=sees_all,
        sees_only_assigned=role == Role.FREELANCER,
        client_ids=frozenset(client_ids),
    )


class Harness:
    """A ContentService wired to fakes, plus the fakes so tests can inspect them."""

    CLIENT_ID = 5
    ORGANIZATION_ID = 1

    def __init__(self):
        self.repository = InMemoryContentRepository()
        self.audit = RecordingAuditLog()
        self.notifier = RecordingNotifier()
        self.service = ContentService(
            repository=self.repository,
            audit=self.audit,
            clock=lambda: NOW,
            transaction=contextlib.nullcontext,
            notifier=self.notifier,
        )
        self.repository.client_rules[(self.ORGANIZATION_ID, self.CLIENT_ID)] = True
        self.repository.internal_members.add((self.ORGANIZATION_ID, 2))  # a team member
        self.repository.internal_members.add((self.ORGANIZATION_ID, 1))  # the owner, who creates pieces

    def owner(self):
        return actor(Role.OWNER, 1, sees_all=True)

    def create(self, creator, *, assignee_id=None, client_id=CLIENT_ID):
        # The creator is a team member of this organization (capability CREATE_CONTENT).
        self.repository.internal_members.add((creator.organization_id, creator.user_id))
        return self.service.create(
            creator,
            client_id=client_id,
            title="Post",
            networks=[Network.INSTAGRAM.value],
            content_format=ContentFormat.FEED.value,
            assignee_ids=[assignee_id if assignee_id is not None else creator.user_id],
            planned_for=NOW,
        )
