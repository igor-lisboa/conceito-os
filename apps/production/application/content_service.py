"""Use cases for content. This is the only way the outside world changes a piece of content.

Every public method follows the same steps:
1. Check the actor's role may do this (capability).
2. Load the piece and check the actor may see it (scope). Out of scope = NotFound.
3. Run the domain method. It raises DomainError if a rule is broken.
4. Save and write the audit events, inside one transaction.

Dependencies come in through the constructor (ports), so tests replace them
with fakes and the Django adapters are plugged in by production/composition.py.
"""

from apps.accounts.permissions import Capability, require_capability
from apps.core.exceptions import DomainError, NotFound
from apps.production.domain.board import KIND_FOR_STATE, NEEDS_APPROVER, NEEDS_SCHEDULER, needs_for
from apps.production.domain.content import (
    BoardDrop,
    ClientApprovalPolicy,
    Content,
    ContentFormat,
    Network,
    VersionData,
)
from apps.production.domain.policy import can_access, can_see_client
from apps.production.domain.states import ContentState

ENTITY_TYPE = "ContentItem"


# Which state changes tell someone something, and what kind of notification they send.
NOTIFICATION_KINDS = {
    (ContentState.IN_PRODUCTION.value, ContentState.INTERNAL_REVIEW.value): "internal_review",
    (ContentState.INTERNAL_REVIEW.value, ContentState.CLIENT_REVIEW.value): "client_review",
    (ContentState.CLIENT_REVIEW.value, ContentState.CHANGES_REQUESTED.value): "changes_requested",
    (ContentState.CLIENT_REVIEW.value, ContentState.APPROVED.value): "approved_by_client",
    (ContentState.INTERNAL_REVIEW.value, ContentState.IN_PRODUCTION.value): "internal_rejected",
    (ContentState.SCHEDULED.value, ContentState.FAILED.value): "publish_failed",
}


class ContentService:
    """Application use cases for content. Each one checks the actor's capability, then calls the domain rules."""
    def __init__(self, *, repository, audit, clock, transaction, notifier=None, tasks=None):
        self.repository = repository
        self.audit = audit
        self.clock = clock  # callable returning the current datetime
        self.transaction = transaction  # callable returning a context manager
        self.notifier = notifier  # optional: None disables notifications (used in some tests)
        self.tasks = tasks  # optional: TaskDates port, moves the related tasks (CAL-003)

    # --- creating ----------------------------------------------------------

    def create(
        self,
        actor,
        *,
        client_id,
        title,
        networks,
        content_format="",
        network_formats=None,
        network_accounts=None,
        assignee_ids,
        planned_for,
        card_text="",
        art_reference="",
        version=None,
        campaign_id=None,
    ):
        """Create a content piece for a client the actor can see."""
        require_capability(actor, Capability.CREATE_CONTENT)
        if not can_see_client(actor, client_id):
            raise NotFound("Client not found.")

        approval_required = self.repository.client_approval_rule(actor.organization_id, client_id)
        if approval_required is None:
            raise NotFound("Client not found.")
        # Every assignee must be a team member of this organization (end customers cannot be responsible).
        for user_id in assignee_ids or []:
            if not self.repository.is_internal_member(actor.organization_id, user_id):
                raise DomainError("Each person responsible must be a member of the same organization.")
        # A campaign of another client is "not found", like a client the person cannot see (SEC-017).
        if campaign_id is not None and not self.repository.campaign_belongs_to_client(
            actor.organization_id, client_id, campaign_id
        ):
            raise NotFound("Campaign not found.")
        self._check_accounts(actor, client_id, network_accounts)

        content = Content.create(
            organization_id=actor.organization_id,
            client_id=client_id,
            assignee_ids=list(assignee_ids or []),
            title=title,
            networks=[Network(network) for network in networks or []],
            content_format=ContentFormat(content_format) if content_format else None,
            network_formats=network_formats or {},
            network_accounts=network_accounts or {},
            client_approval_required=approval_required,
            planned_for=planned_for,
            card_text=card_text,
            art_reference=art_reference,
            campaign_id=campaign_id,
            first_version=version or VersionData(),
            created_by_user_id=actor.user_id,
        )
        with self.transaction():
            self.repository.save(content)
            self._audit(actor, content)
        if content.assignee_ids and self.notifier is not None:
            self.notifier.notify_assigned(
                organization_id=content.organization_id,
                client_id=content.client_id,
                content_id=content.id,
                title=content.title,
                user_ids=list(content.assignee_ids),
                actor_user_id=actor.user_id,
            )
        return content.id

    # --- editing and manual moves -----------------------------------------

    def add_version(self, actor, content_id, version, *, confirmed=False):
        """Add a version. Replacing an approved version needs `confirmed`: the approval is removed (PRO-024)."""
        require_capability(actor, Capability.EDIT_CONTENT)
        if version.network_accounts:
            content = self._load(actor, content_id)
            self._check_accounts(actor, content.client_id, version.network_accounts, kept=content.network_accounts)
        return self._change(
            actor,
            content_id,
            lambda c: c.add_version(version, created_by_user_id=actor.user_id, confirmed=confirmed),
        )

    def update_details(self, actor, content_id, *, assignee_ids, campaign_id=None, card_text="", art_reference=""):
        """Save the internal fields of a piece: no new version, no state change (PRO-048, PRO-051)."""
        require_capability(actor, Capability.EDIT_CONTENT)
        content = self._load(actor, content_id)
        for user_id in assignee_ids or []:
            if not self.repository.is_internal_member(actor.organization_id, user_id):
                raise DomainError("Each person responsible must be a member of the same organization.")
        previous_assignees = set(content.assignee_ids)
        # A campaign of another client is "not found" (SEC-017), as on create. The one the piece already has stays
        # valid even after it was deleted, so saving the piece never loses it (D-169).
        if campaign_id not in (None, content.campaign_id) and not self.repository.campaign_belongs_to_client(
            actor.organization_id, content.client_id, campaign_id
        ):
            raise NotFound("Campaign not found.")
        result = self._change(
            actor,
            content_id,
            lambda c: c.update_internal(
                assignee_ids=list(assignee_ids or []),
                campaign_id=campaign_id,
                card_text=card_text,
                art_reference=art_reference,
            ),
        )
        added = sorted(set(assignee_ids or []) - previous_assignees)
        if added and self.notifier is not None:
            self.notifier.notify_assigned(
                organization_id=content.organization_id,
                client_id=content.client_id,
                content_id=content.id,
                title=content.title,
                user_ids=added,
                actor_user_id=actor.user_id,
            )
        return result

    def move_to(self, actor, content_id, target):
        """Move a piece to another board column, if the state rules allow the move by hand."""
        require_capability(actor, Capability.EDIT_CONTENT)
        return self._change(actor, content_id, lambda c: c.move_to(ContentState(target)))

    def send_new_to_review(self, actor, content_id):
        """Take a new piece through the same steps the buttons do, up to internal review, all or nothing (PRO-063)."""
        with self.transaction():
            for target in (ContentState.PLANNED, ContentState.IN_PRODUCTION, ContentState.INTERNAL_REVIEW):
                self.move_to(actor, content_id, target)

    def move_card(
        self, actor, content_id, *, column_id, reason="", when=None, link="", approver_ids=(), confirmed=False,
        links=None,
    ):
        """A drop on the board (DLV-034, PRO-034 to PRO-042). Who may drop where is checked here, not only on the page.

        A drop into the same column does nothing. Approvers are picked from the client's own people (PRO-039).
        """
        require_capability(actor, Capability.EDIT_CONTENT)
        target = self.repository.board_column(actor.organization_id, column_id)
        if target is None or target.archived:
            raise DomainError("Choose a column of this board.")
        content = self._load(actor, content_id)
        if content.column_id == target.id:
            return content
        from_name, from_kind = self._column_of(actor, content)
        needs = needs_for(from_kind, target.kind)
        if NEEDS_APPROVER in needs:
            require_capability(actor, Capability.APPROVE_INTERNAL)
        if NEEDS_SCHEDULER in needs:
            require_capability(actor, Capability.SCHEDULE_CONTENT)
        people = self.repository.client_people(actor.organization_id, content.client_id)
        chosen = []
        for approver in approver_ids:
            if str(approver) not in people:
                raise DomainError("Choose people of this client as approvers.")
            chosen.append(people[str(approver)])
        policy = self.repository.client_approval_policy(actor.organization_id, content.client_id)
        drop = BoardDrop(
            target_column_id=target.id,
            target_column_name=target.name,
            target_kind=target.kind,
            from_column_name=from_name,
            reason=reason,
            when=when,
            link=link,
            links=links,
            approver_ids=tuple(chosen),
            confirmed=confirmed,
        )
        return self._change(
            actor,
            content_id,
            lambda c: c.move_on_board(
                drop, actor_user_id=actor.user_id, now=self.clock(), policy=policy or ClientApprovalPolicy()
            ),
        )

    def record_manual_approval(self, actor, content_id, *, approver_ids, reason):
        """The team records approvals the client gave outside the platform, on their behalf (DLV-035, PRO-039).

        Each chosen person must be a person of this client. The rule decides when the piece is approved.
        """
        require_capability(actor, Capability.APPROVE_INTERNAL)
        content = self._load(actor, content_id)
        people = self.repository.client_people(actor.organization_id, content.client_id)
        chosen = []
        for approver in approver_ids:
            if str(approver) not in people:
                raise DomainError("Choose people of this client as approvers.")
            chosen.append(people[str(approver)])
        policy = self.repository.client_approval_policy(actor.organization_id, content.client_id)
        return self._change(
            actor,
            content_id,
            lambda c: c.approve_by_hand(
                chosen, recorded_by_user_id=actor.user_id, reason=reason, policy=policy or ClientApprovalPolicy()
            ),
        )

    def record_view(self, actor, content_id):
        """A client person opened the current version in the portal (POR-027, PRO-045). It is not an approval."""
        require_capability(actor, Capability.ACCESS_PORTAL)
        content = self._load(actor, content_id)
        self.repository.record_view(actor.organization_id, content.id, actor.user_id)

    def _column_of(self, actor, content):
        """The name and kind of the card's column. A card in no column (Unset) takes the kind of its state."""
        current = None
        if content.column_id is not None:
            current = self.repository.board_column(actor.organization_id, content.column_id)
        if current is None:
            return "Unset", KIND_FOR_STATE[content.state]
        return current.name, current.kind

    def reschedule(self, actor, content_id, *, when, reason, confirmed=False):
        """Change the planned date and record the reason (PRO-015, PRO-016, PRO-024)."""
        require_capability(actor, Capability.EDIT_CONTENT)
        previous = self._load(actor, content_id).planned_for
        content = self._change(
            actor,
            content_id,
            lambda c: c.reschedule(when, reason=reason, confirmed=confirmed, actor_user_id=actor.user_id),
        )
        if self.tasks is not None and previous is not None:
            self.tasks.follow_planned_date(
                content.organization_id, content.id, previous=previous, current=content.planned_for
            )
        return content

    # --- approvals ---------------------------------------------------------

    def decide_internal(self, actor, content_id, *, approve, comment=""):
        """Record the internal review decision: approve, or ask for changes with a comment."""
        require_capability(actor, Capability.APPROVE_INTERNAL)
        content = self._load(actor, content_id)
        policy = self.repository.client_approval_policy(actor.organization_id, content.client_id)
        return self._change(
            actor,
            content_id,
            lambda c: c.decide_internal(
                approve=approve, comment=comment, actor_user_id=actor.user_id, policy=policy
            ),
        )

    def decide_client(self, actor, content_id, *, approve, comment="", evidence=None):
        """A client's decision. `evidence` is given only for a decision through an approval link (POR-015 to POR-017).

        A link decision needs the typed name, and counts as the one approval the link allows: the rule is
        fixed at one approval when approval without login is on (D-61), so the client's own rule is not read.
        """
        require_capability(actor, Capability.CLIENT_APPROVE)
        content = self._load(actor, content_id)
        if evidence is not None:
            if not (evidence.get("typed_name") or "").strip():
                raise DomainError("Type your name to record the decision.")
            policy = ClientApprovalPolicy()
        else:
            # The rule and the number of people who can approve are read now, at the decision (PRO-007).
            policy = self.repository.client_approval_policy(actor.organization_id, content.client_id)
            policy = policy or ClientApprovalPolicy()
        return self._change(
            actor,
            content_id,
            lambda c: c.decide_client(
                approve=approve,
                comment=comment,
                actor_user_id=actor.user_id,
                policy=policy,
                evidence=evidence,
            ),
        )

    # --- scheduling and publishing ----------------------------------------

    def schedule(self, actor, content_id, *, when):
        """Schedule an approved piece for a date."""
        require_capability(actor, Capability.SCHEDULE_CONTENT)
        return self._change(actor, content_id, lambda c: c.schedule(when, now=self.clock()))

    def unschedule(self, actor, content_id):
        """Take a scheduled piece back to approved."""
        require_capability(actor, Capability.SCHEDULE_CONTENT)
        return self._change(actor, content_id, lambda c: c.unschedule())

    def mark_published(self, actor, content_id, *, url="", links=None):
        """Record that a piece was published, with its link, or `links` {account id: link} when it has several."""
        require_capability(actor, Capability.SCHEDULE_CONTENT)
        return self._change(actor, content_id, lambda c: c.mark_published(now=self.clock(), url=url, links=links))

    def undo_publish(self, actor, content_id, *, reason):
        """Undo a publication recorded by mistake (PRO-025)."""
        require_capability(actor, Capability.SCHEDULE_CONTENT)
        return self._change(actor, content_id, lambda c: c.undo_publish(reason=reason))

    def undo_client_approval(self, actor, content_id):
        """The client undoes her own approval within the undo time (D-126). A request for changes cannot be undone."""
        require_capability(actor, Capability.CLIENT_APPROVE)
        return self._change(
            actor, content_id,
            lambda c: c.undo_client_approval(actor_user_id=actor.user_id, now=self.clock()),
        )

    def mark_failed(self, actor, content_id, *, reason):
        """Record a failed publication with its reason. The piece is kept, not deleted (D-85)."""
        require_capability(actor, Capability.SCHEDULE_CONTENT)
        return self._change(actor, content_id, lambda c: c.mark_failed(reason))

    def delete(self, actor, content_id):
        """Delete a post (DAT-007: kept, hidden). Its open tasks are canceled with the facts of the deletion.

        Who may delete: the people who can edit content (Igor, 2026-12-23) and who can also change every open
        task of the post, because those tasks are canceled with it. A scheduled or published post is refused
        until the team undoes that first.
        """
        require_capability(actor, Capability.EDIT_CONTENT)
        content = self._load(actor, content_id)
        content.check_deletable()
        # Deleting cancels the open tasks, so the actor must be able to change every one of them (Igor, 2026-12-23).
        open_tasks = self.tasks.open_tasks(actor.organization_id, content_id) if self.tasks else []
        if not all(actor.can_change_task(client_id, people) for client_id, *people in open_tasks):
            raise DomainError(
                "This post has open tasks you cannot change, so you cannot delete it. "
                "Ask someone who can change those tasks to delete it."
            )
        when = self.clock()
        facts = content.deletion_facts(deleted_by_user_id=actor.user_id, when=when)
        with self.transaction():
            content.mark_deleted(deleted_by_user_id=actor.user_id, when=when)
            self.repository.mark_deleted(
                actor.organization_id, content_id, when=when, deleted_by_user_id=actor.user_id,
            )
            if self.tasks is not None:
                self.tasks.cancel_open_for_content(
                    actor.organization_id, content_id, details=facts, when=when
                )
            self._audit(actor, content)
        return content

    def restore(self, actor, content_id):
        """Make a deleted post live again (D-137, Claude's call: owners and managers, APPROVE_INTERNAL).

        The post comes back in the state it had. Its tasks that were canceled by the deletion stay canceled.
        """
        require_capability(actor, Capability.APPROVE_INTERNAL)
        content = self.repository.get(actor.organization_id, content_id, include_deleted=True)
        if content is None or not can_access(actor, content):
            raise NotFound("Deleted post not found.")
        when = self.clock()
        with self.transaction():
            if not self.repository.restore(actor.organization_id, content_id):
                raise NotFound("Deleted post not found.")
            self.audit.record(
                organization_id=actor.organization_id,
                actor_user_id=actor.user_id,
                action="content.restored",
                entity_type=ENTITY_TYPE,
                entity_id=content_id,
                metadata={"at": when.isoformat()},
            )
        return content

    # --- internals ---------------------------------------------------------

    def _check_accounts(self, actor, client_id, network_accounts, *, kept=None):
        """Each account must be of this client and of that network, and in use (PRO-061, SEC-017). An account the post
        already has stays valid after it came off the client, so saving the post never loses it."""
        if not network_accounts:
            return
        in_use = self.repository.client_accounts(actor.organization_id, client_id)
        for network, chosen in network_accounts.items():
            allowed = set(in_use.get(network, [])) | set((kept or {}).get(network, []))
            if not {str(account) for account in chosen} <= allowed:
                raise DomainError("Choose accounts of this client only.")

    def _change(self, actor, content_id, operation):
        content = self._load(actor, content_id)
        with self.transaction():
            operation(content)
            self.repository.save(content)
            self._audit(actor, content)
        return content

    def _load(self, actor, content_id):
        content = self.repository.get(actor.organization_id, content_id)
        if content is None or not can_access(actor, content):
            raise NotFound("Content not found.")
        return content

    def _audit(self, actor, content):
        for event in content.pull_events():
            self.audit.record(
                organization_id=actor.organization_id,
                actor_user_id=actor.user_id,
                action=event.name,
                entity_type=ENTITY_TYPE,
                entity_id=content.id,
                metadata=event.data,
            )
            if event.name == "content.state_changed":
                self._notify(actor, content, event.data)
            if event.name == "content.client_approval_recorded":
                self._notify_client_progress(actor, content, event.data)

    def _notify_client_progress(self, actor, content, progress):
        """Tell the client people who have not approved yet how many have (PRO-022).

        One message per new count of approvals, so nobody gets the same count twice.
        """
        if self.notifier is None:
            return
        event_key = (
            f"client_approval_progress:{content.id}:{progress['version']}:{progress['approvals']}"
        )
        self.notifier.notify(
            kind="client_approval_progress",
            organization_id=content.organization_id,
            client_id=content.client_id,
            content_id=content.id,
            title=content.title,
            assignee_ids=content.assignee_ids,
            actor_user_id=actor.user_id,
            event_key=event_key,
            extra={"approved": progress["approvals"], "needed": progress["needed"]},
            exclude_user_ids=sorted(content.client_approvers()),
        )

    def _notify(self, actor, content, change):
        kind = NOTIFICATION_KINDS.get((change["from"], change["to"]))
        if kind is None or self.notifier is None:
            return
        # One notification per event: the same change of the same version is never sent twice.
        event_key = f"{kind}:{content.id}:{len(content.versions)}:{len(content.approvals)}"
        extra = {"reason": change["comment"]} if kind == "publish_failed" else None
        if kind in ("approved_by_client", "changes_requested") and change.get("via") in ("manual", "link"):
            # NTF-016: name how the decision was given. A portal decision needs no note.
            extra = {"how": change["via"]}
            if change["via"] == "link":
                extra["by"] = change.get("typed_name", "")
            else:
                extra["by_user_id"] = change.get("by_user_id")
        self.notifier.notify(
            kind=kind,
            organization_id=content.organization_id,
            client_id=content.client_id,
            content_id=content.id,
            title=content.title,
            assignee_ids=content.assignee_ids,
            actor_user_id=actor.user_id,
            event_key=event_key,
            extra=extra,
        )
