"""What a copy of a client carries from one instance to another (DTR-002, DTR-003).

EVERY table of the project is in exactly one of the three lists below. `tests/test_registry.py` fails when a new table
is in none of them, so nobody can add client data and forget it here.

- COPIED: the client's own records. All their columns travel, so a new column needs no change here.
- MATCHED: records the client shares with others (people, board columns, categories). The other instance uses its own
  record when it has the same one, and gets a new one when it does not.
- NOT_COPIED: everything else, with the reason.
"""

import hashlib
import json
import secrets
from collections.abc import Callable
from dataclasses import dataclass

from django.apps import apps
from django.db.models import Q
from django.utils import timezone


@dataclass(frozen=True)
class Copied:
    label: str
    # A row is the client's when one of these paths leads to the client...
    paths: tuple = ()
    # ...or when one of these links leads to a record that is itself the client's.
    parents: tuple = ()
    # Columns that never leave this instance, and what fills them on the other one.
    left_out: tuple = ()
    on_arrival: Callable | None = None
    # Rows that are never changed after they are written, not even by a copy that replaces.
    never_replaced: bool = False

    @property
    def model(self):
        return apps.get_model(self.label)


def close_link(link):
    """An approval link arrives revoked and without its token: the client gets a new link (DTR-006)."""
    link.token = ""
    link.token_hash = hashlib.sha256(secrets.token_bytes(32)).hexdigest()
    link.revoked_at = link.revoked_at or timezone.now()


# In order: a table comes after the tables it points to.
COPIED = (
    Copied("clients.Client", ("pk",)),
    Copied("clients.ClientNetworkHandle", ("client",)),
    Copied("clients.ClientAccess", ("client",)),
    Copied("clients.ClientBriefing", ("client",)),
    Copied("clients.BrandXray", ("client",)),
    Copied("clients.XrayActionItem", parents=("xray",)),
    Copied("clients.BrandAsset", ("client",)),
    Copied("clients.Campaign", ("client",)),
    Copied("clients.CampaignMessage", parents=("campaign",)),
    Copied(
        "portal.ApprovalLink", ("client",), left_out=("token", "token_hash"), on_arrival=close_link,
        never_replaced=True,
    ),
    Copied("portal.ApprovalLinkAccess", parents=("approval_link",), never_replaced=True),
    Copied("portal.ClientChatMessage", ("client",)),
    Copied("production.ContentItem", ("client",)),
    Copied("production.ContentNetwork", parents=("content",)),
    Copied("production.ContentVersion", parents=("content",)),
    Copied("production.Approval", parents=("content",)),
    Copied("production.ApprovalView", parents=("content",)),
    Copied("production.Comment", parents=("content",)),
    Copied("onboarding.Checklist", ("client",)),
    Copied("onboarding.ChecklistStep", parents=("checklist",)),
    Copied("onboarding.Briefing", ("client",)),
    Copied("onboarding.BriefingVersion", parents=("briefing",), never_replaced=True),
    Copied("strategy.SeasonalProfile", ("client",)),
    Copied("strategy.SeasonalPick", ("client",)),
    Copied("strategy.Competitor", ("client",)),
    Copied("strategy.ResearchClaim", ("client",)),
    Copied("strategy.StrategyVersion", ("client",)),
    Copied("strategy.IdentityVersion", ("client",)),
    Copied("strategy.MonthPlan", ("client",)),
    Copied("finance.RecurringSeries", ("client", "entries__client")),
    Copied("finance.AgencyInvoice", ("client",)),
    Copied("finance.TimeEntry", ("client",)),
    Copied("finance.ClientScope", ("client",)),
    Copied("finance.FinanceEntry", ("client",), parents=("series",)),
    Copied("boosts.Boost", ("client",)),
    Copied("reports.MetricEntry", ("client",)),
    # A lead that is not a client yet is the client's when a task or a proposal of the client is about it.
    Copied("crm.Lead", ("client", "tasks__client", "proposals__client")),
    Copied("crm.LeadMove", parents=("lead",)),
    Copied("crm.OutreachDraft", parents=("lead",)),
    Copied("crm.Proposal", ("client",), parents=("lead",)),
    Copied("crm.ProposalDocument", parents=("proposal",)),
    Copied("tasks.Task", ("client",), parents=("content", "boost", "xray_item", "lead")),
    # The history of all the records above. It has no link to a client: see `rows_of`.
    Copied("core.AuditEvent", never_replaced=True),
)

MATCHED = ("accounts.User", "accounts.Membership", "production.BoardColumn", "finance.FinanceCategory")
# A person's columns that never travel: the password, the sign-in and the powers over the platform (DTR-006).
USER_LEFT_OUT = ("password", "last_login", "is_superuser", "is_staff", "username")

NOT_COPIED = {
    "accounts.Organization": "The copy goes into the organization the other instance was set up with.",
    "accounts.MFADevice": "A secret of a person's sign-in on this instance.",
    "accounts.LoginFailure": "Sign-in attempts on this instance.",
    "accounts.User_groups": "Powers over the platform, not client data.",
    "accounts.User_user_permissions": "Powers over the platform, not client data.",
    "production.ContentItem_assignees": "Travels inside each post.",
    "notifications.Notification": "A person's alerts on this instance; what they are about is copied.",
    "notifications.NotificationPreference": "A person's own setting.",
    "finance.MonthOpeningBalance": "The agency's balance, not a client's.",
    "finance.PersonRate": "What the agency pays its people, not client data.",
    "onboarding.StandardStep": "The agency's own list, not a client's. A client's checklist travels with its steps.",
    "strategy.AgencyDate": "The agency's own dates, not a client's. The dates chosen for a client travel.",
    "strategy.SeasonalLeadTime": "How the agency works, not client data.",
    "crm.DocumentTemplate": "The agency's own texts, not a client's. The documents made from them travel.",
    "holidays.Holiday": "Public holidays, loaded on each instance.",
    "emails.Email": "Emails this instance sent, read by its platform administrator only.",
    "emails.EmailAttempt": "Travels with nothing: the history of those emails.",
    "emails.EmailOpen": "Travels with nothing: when those emails were opened.",
    "ai.AiCall": "What this instance asked of the AI and its cost, not client data.",
    "core.ScheduledRun": "Technical: when a daily job last ran here.",
}

EXPORTED = "client.data_exported"
IMPORTED = "client.data_imported"

BY_LABEL = {copied.label: copied for copied in COPIED}


def rows_of(copied, client):
    """Every row of one table that belongs to the client, deleted ones included."""
    manager = copied.model._base_manager
    if copied.label == "core.AuditEvent":
        about = Q()
        for other in COPIED:
            if other is not copied:
                about |= Q(entity_id__in=rows_of(other, client).values("pk"))
        # The copy's own events tell the story of one instance.
        return manager.filter(about, organization=client.organization_id).exclude(action__in=(EXPORTED, IMPORTED))
    linked = Q()
    for path in copied.paths:
        linked |= Q(pk__in=manager.filter(**{path: client.pk}).values("pk"))
    for link in copied.parents:
        parent = BY_LABEL[copied.model._meta.get_field(link).related_model._meta.label]
        linked |= Q(**{f"{link}__in": rows_of(parent, client).values("pk")})
    rows = manager.filter(linked)
    if has_own_client(copied):  # reached through a shared record, but another client's: it stays (SEC-017)
        rows = rows.filter(Q(client__isnull=True) | Q(client=client.pk))
    return rows


def has_own_client(copied):
    return any(field.name == "client" for field in copied.model._meta.concrete_fields)


def columns_of(model, left_out=()):
    return [field for field in model._meta.concrete_fields if field.name not in left_out]


def schema_version():
    """Changes with any table or column that travels: two instances must agree before data moves (DTR-007)."""
    tables = {copied.label: copied.model for copied in COPIED}
    tables.update({label: apps.get_model(label) for label in MATCHED})
    described = {
        label: sorted(
            [field.name, field.get_internal_type()]
            for field in (*model._meta.concrete_fields, *model._meta.local_many_to_many)
        )
        for label, model in tables.items()
    }
    return hashlib.sha256(json.dumps(described, sort_keys=True).encode()).hexdigest()[:16]
