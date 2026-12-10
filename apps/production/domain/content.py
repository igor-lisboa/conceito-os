"""The Content aggregate: one piece of content and everything that happens to it.

DDD terms used here:
- Aggregate root: `Content`. Other code changes a piece only through its methods,
  so the rules below can never be skipped.
- Value objects: `VersionData`, `Version`, `Approval` (frozen, compared by value).
- Domain events: `Content` records what happened in `_events`; the application
  layer reads them with `pull_events()` and writes the audit log.

No database, no Django, no clock: the caller passes in `now` when time matters.
"""

from dataclasses import dataclass, field

from apps.core.enums import LabeledEnum
from apps.core.exceptions import DomainError

from .states import ContentState, ensure_manual_move, ensure_transition, state_after_edit

PUBLISH_METHOD_MANUAL = "manual"


class Channel(LabeledEnum):
    INSTAGRAM = ("instagram", "Instagram")
    TIKTOK = ("tiktok", "TikTok")


class ContentFormat(LabeledEnum):
    FEED = ("feed", "Feed")
    CAROUSEL = ("carousel", "Carousel")
    REELS = ("reels", "Reels")
    STORY = ("story", "Stories")
    TIKTOK_VIDEO = ("tiktok_video", "TikTok video")


class ApprovalStage(LabeledEnum):
    INTERNAL = ("internal", "Internal review")
    CLIENT = ("client", "Client")


class ApprovalDecision(LabeledEnum):
    APPROVED = ("approved", "Approved")
    CHANGES_REQUESTED = ("changes_requested", "Changes requested")
    # Recorded when the team confirms a change after client approval: earlier client approvals of
    # the same version stop counting from here on (PRO-024). The history keeps them.
    APPROVAL_REMOVED = ("approval_removed", "Approval removed")


@dataclass(frozen=True)
class VersionData:
    caption: str = ""
    cta: str = ""
    script: str = ""
    media_url: str = ""


@dataclass(frozen=True)
class Version:
    number: int
    data: VersionData
    created_by_user_id: int | None


@dataclass(frozen=True)
class Approval:
    """A decision tied to the exact version the person saw (PRO-008)."""

    version_number: int
    stage: ApprovalStage
    decision: ApprovalDecision
    comment: str
    actor_user_id: int | None


# How many client approvals a version needs (PRO-007, CLI-010). "any": one person of the client
# approves. "all": every person with access to the brand approves. "minimum": at least N people.
CLIENT_APPROVAL_ANY = "any"
CLIENT_APPROVAL_ALL = "all"
CLIENT_APPROVAL_MINIMUM = "minimum"
CLIENT_APPROVAL_MODES = (CLIENT_APPROVAL_ANY, CLIENT_APPROVAL_ALL, CLIENT_APPROVAL_MINIMUM)


@dataclass(frozen=True)
class ClientApprovalPolicy:
    """The client's approval rule, and how many people can approve it right now.

    `contacts` is the number of end-client people with access to the brand at decision time.
    The count needed never exceeds it, so a rule cannot ask for more people than exist.
    """

    mode: str = CLIENT_APPROVAL_ANY
    minimum: int = 1
    contacts: int = 1

    def approvals_needed(self):
        if self.mode == CLIENT_APPROVAL_ALL:
            return max(1, self.contacts)
        if self.mode == CLIENT_APPROVAL_MINIMUM:
            return max(1, min(self.minimum, self.contacts))
        return 1


@dataclass(frozen=True)
class DomainEvent:
    name: str
    data: dict


class ConfirmationRequired(DomainError):
    """The change needs the person's confirmation first, because it removes a client approval (PRO-024).

    The web edge shows the confirmation; the same call with confirmed=True then goes through.
    """


# Not allowed while the piece is scheduled or published (PRO-016, PRO-025).
PLANNED_DATE_LOCKED_STATES = {ContentState.SCHEDULED, ContentState.PUBLISHED}


def _iso(value):
    return value.isoformat() if value else None


def _require_text(text, message):
    if not text or not text.strip():
        raise DomainError(message)


@dataclass
class Content:
    organization_id: int
    client_id: int
    title: str
    channel: Channel
    content_format: ContentFormat
    client_approval_required: bool
    owner_id: int | None = None
    campaign_id: int | None = None
    state: ContentState = ContentState.DRAFT
    versions: list = field(default_factory=list)
    approvals: list = field(default_factory=list)
    scheduled_for: object = None
    planned_for: object = None
    published_at: object = None
    published_url: str = ""
    publish_method: str = ""
    failure_reason: str = ""
    id: int | None = None  # set by the repository when the piece is first saved
    _events: list = field(default_factory=list, repr=False)

    # --- creation ----------------------------------------------------------

    @classmethod
    def create(cls, *, first_version, created_by_user_id, **fields):
        content = cls(**fields)
        content.versions.append(Version(number=1, data=first_version, created_by_user_id=created_by_user_id))
        content._emit("content.created", {"title": content.title, "client_id": str(content.client_id)})
        return content

    # --- read helpers ------------------------------------------------------

    @property
    def latest_version(self):
        return self.versions[-1]

    def pull_events(self):
        """Return the events recorded since the last call, and clear them."""
        events, self._events = self._events, []
        return events

    # --- editing -----------------------------------------------------------

    def add_version(self, data, *, created_by_user_id, confirmed=False):
        """Save a new version. Approved or client-reviewed pieces go back to internal review.

        When the client already approved the current version, the change removes that approval, but
        only after the person confirmed it (PRO-024).
        """
        state_after_edit(self.state)  # refuses scheduled and published pieces first
        if self.client_approvers() and not confirmed:
            raise ConfirmationRequired(
                "The client already approved this version. Confirm the change: the approval is removed "
                "and the piece goes back to internal review."
            )
        if self.client_approvers():
            self.remove_client_approval(
                reason="Text changed after the client approved it.", actor_user_id=created_by_user_id
            )

        new_state = state_after_edit(self.state)
        number = len(self.versions) + 1
        self.versions.append(Version(number=number, data=data, created_by_user_id=created_by_user_id))
        self._emit("content.version_added", {"number": number})

        if new_state != self.state:
            self._change_state(new_state, comment="Content edited; a new review is needed.")

    def move_to(self, target):
        """A manual move between the early stages (see MANUAL_MOVES)."""
        ensure_manual_move(self.state, target)
        self._change_state(target)

    # --- approvals ---------------------------------------------------------

    def decide_internal(self, *, approve, comment, actor_user_id, policy=None):
        if self.state != ContentState.INTERNAL_REVIEW:
            raise DomainError("This content is not in internal review.")

        if approve:
            target = ContentState.CLIENT_REVIEW if self.client_approval_required else ContentState.APPROVED
            # Nobody on the client's side could approve, so the piece would wait forever (PRO-022).
            if target == ContentState.CLIENT_REVIEW and policy is not None and policy.contacts < 1:
                raise DomainError(
                    "Add at least one person who can approve this client's content before sending it for approval."
                )
        else:
            _require_text(comment, "Explain what needs to change.")
            target = ContentState.IN_PRODUCTION

        self._record_approval(ApprovalStage.INTERNAL, approve, comment, actor_user_id)
        self._change_state(target, comment=comment)

    def client_approvers(self):
        """The people whose approval of the current version still counts on the client's side.

        An approval removed by the team (PRO-024) stops counting; the history keeps it.
        """
        number = self.latest_version.number
        counting = set()
        for approval in self.approvals:
            if approval.stage != ApprovalStage.CLIENT or approval.version_number != number:
                continue
            if approval.decision == ApprovalDecision.APPROVAL_REMOVED:
                counting = set()
            elif approval.decision == ApprovalDecision.APPROVED and approval.actor_user_id is not None:
                counting.add(approval.actor_user_id)
        return counting

    def remove_client_approval(self, *, reason, actor_user_id):
        """Stop the client's approvals of the current version from counting, after the team confirmed it (PRO-024).

        The piece goes back to internal review, the same as an edit after approval (PRO-013).
        """
        _require_text(reason, "Explain why the approval is removed.")
        self.approvals.append(Approval(
            version_number=self.latest_version.number,
            stage=ApprovalStage.CLIENT,
            decision=ApprovalDecision.APPROVAL_REMOVED,
            comment=reason.strip(),
            actor_user_id=actor_user_id,
        ))
        self._emit("content.client_approval_removed", {"version": self.latest_version.number})
        if self.state in (ContentState.APPROVED, ContentState.CLIENT_REVIEW, ContentState.FAILED):
            self._change_state(ContentState.INTERNAL_REVIEW, comment=reason.strip())

    def decide_client(self, *, approve, comment, actor_user_id, policy=None):
        """One person of the client approves or asks for changes.

        A request for changes from anyone sends the piece back to production at once. An approval
        counts once per person; the piece is approved when enough people have approved the current
        version (the policy), and waits for the others until then.
        """
        if self.state != ContentState.CLIENT_REVIEW:
            raise DomainError("This content is not waiting for your approval.")
        if not approve:
            _require_text(comment, "Explain the changes you need.")
            self._record_approval(ApprovalStage.CLIENT, approve, comment, actor_user_id)
            self._change_state(ContentState.CHANGES_REQUESTED, comment=comment)
            return

        if actor_user_id is not None and actor_user_id in self.client_approvers():
            raise DomainError("You already approved this version.")
        self._record_approval(ApprovalStage.CLIENT, approve, comment, actor_user_id)
        policy = policy or ClientApprovalPolicy()
        approvers = len(self.client_approvers())
        needed = policy.approvals_needed()
        if approvers >= needed:
            self._change_state(ContentState.APPROVED, comment=comment)
        else:
            self._emit(
                "content.client_approval_recorded",
                {"version": self.latest_version.number, "approvals": approvers, "needed": needed},
            )

    # --- scheduling and publishing ----------------------------------------

    def schedule(self, when, *, now):
        if when is None:
            raise DomainError("Enter the publishing date.")
        if when <= now:
            raise DomainError("The publishing date must be in the future.")
        self._change_state(ContentState.SCHEDULED, scheduled_for=when, failure_reason="")

    def unschedule(self):
        self._change_state(ContentState.APPROVED, scheduled_for=None)

    # --- planning ----------------------------------------------------------

    def reschedule(self, when, *, reason, confirmed=False, actor_user_id=None):
        """Change the planned date. Needs a reason, which is recorded.

        A change after client approval needs confirmation; the confirmed change removes the approval
        and sends the piece back to internal review (PRO-024). The state is otherwise unchanged.
        """
        if self.state == ContentState.PUBLISHED:
            raise DomainError("Published content cannot be changed. Undo the publication first.")
        if self.state == ContentState.SCHEDULED:
            raise DomainError("Remove the schedule before changing the planned date.")
        if when is None:
            raise DomainError("Enter the planned date.")
        _require_text(reason, "Explain why the date changes.")
        if self.client_approvers():
            if not confirmed:
                raise ConfirmationRequired(
                    "The client already approved this version. Confirm the change: the approval is removed "
                    "and the piece goes back to internal review."
                )
            self.remove_client_approval(reason=reason, actor_user_id=actor_user_id)
        previous = self.planned_for
        self.planned_for = when
        self._emit(
            "content.planned_date_changed",
            {"from": _iso(previous), "to": _iso(when), "reason": reason.strip()},
        )

    def undo_publish(self, *, reason):
        """Undo a publication recorded by mistake (PRO-025). The piece goes back to Approved.

        The published link and time are cleared; the approval stays, so the piece can be scheduled again.
        """
        if self.state != ContentState.PUBLISHED:
            raise DomainError("Only published content can have its publication undone.")
        _require_text(reason, "Explain why the publication is undone.")
        self._change_state(
            ContentState.APPROVED, comment=reason.strip(), published_at=None, published_url="", publish_method=""
        )

    def mark_published(self, *, now, url="", method=PUBLISH_METHOD_MANUAL):
        """The team posted the piece. The link, when given, is kept as proof; the method says how (INT-010).

        Only the manual method exists until the network integrations do (INT-010, PROPOSAL).
        """
        if method != PUBLISH_METHOD_MANUAL:
            raise DomainError(f"Unknown publish method: {method}")
        # Decided 2026-11-16 (TD-S6, answer 7A): a manual publication always keeps the link as proof.
        if not url or not url.strip():
            raise DomainError("Enter the link to the published post.")
        self._change_state(
            ContentState.PUBLISHED,
            published_at=now,
            published_url=url.strip(),
            publish_method=method,
        )

    def mark_failed(self, reason):
        """A failure stays visible as failed. It is never recorded as published."""
        _require_text(reason, "Describe the publishing failure.")
        self._change_state(ContentState.FAILED, comment=reason, failure_reason=reason)

    # --- internals ---------------------------------------------------------

    def _change_state(self, target, *, comment="", **fields):
        ensure_transition(self.state, target)
        previous = self.state
        self.state = target
        for name, value in fields.items():
            setattr(self, name, value)
        self._emit(
            "content.state_changed",
            {"from": previous.value, "to": target.value, "comment": comment},
        )

    def _record_approval(self, stage, approve, comment, actor_user_id):
        decision = ApprovalDecision.APPROVED if approve else ApprovalDecision.CHANGES_REQUESTED
        approval = Approval(
            version_number=self.latest_version.number,
            stage=stage,
            decision=decision,
            comment=comment,
            actor_user_id=actor_user_id,
        )
        self.approvals.append(approval)
        self._emit(
            "content.approval_recorded",
            {"stage": stage.value, "decision": decision.value, "version": approval.version_number},
        )

    def _emit(self, name, data):
        self._events.append(DomainEvent(name=name, data=data))
