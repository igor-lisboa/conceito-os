"""The Content aggregate: one piece of content and everything that happens to it.

DDD terms used here:
- Aggregate root: `Content`. Other code changes a piece only through its methods,
  so the rules below can never be skipped.
- Value objects: `VersionData`, `Version`, `Approval` (frozen, compared by value).
- Domain events: `Content` records what happened in `_events`; the application
  layer reads them with `pull_events()` and writes the audit log.

No database, no Django, no clock: the caller passes in `now` when time matters.
"""

import datetime as dt
from dataclasses import dataclass, field, replace

from apps.core.enums import LabeledEnum
from apps.core.exceptions import DomainError

from .board import KIND_FOR_STATE, ColumnKind
from .states import ContentState, ensure_manual_move, ensure_transition, state_after_edit

PUBLISH_METHOD_MANUAL = "manual"
# Recorded when a drop asks for a reason and the person left it empty (PRO-042 removal, G-57).
BOARD_MOVE_REASON = "Moved by hand on the board"
MOVE_REASON_REQUIRED = "Write the reason for this move."
WORK_STATES = {ContentState.DRAFT, ContentState.PLANNED, ContentState.IN_PRODUCTION, ContentState.INTERNAL_REVIEW}


class Network(LabeledEnum):
    """The social networks a post goes to (PRO-046). A post has at least one."""

    INSTAGRAM = ("instagram", "Instagram")
    FACEBOOK = ("facebook", "Facebook")
    TIKTOK = ("tiktok", "TikTok")
    YOUTUBE = ("youtube", "YouTube")
    LINKEDIN = ("linkedin", "LinkedIn")
    WHATSAPP = ("whatsapp", "WhatsApp")
    TELEGRAM = ("telegram", "Telegram")
    TWITTER = ("twitter", "Twitter (X)")


class ContentFormat(LabeledEnum):
    """The formats a post can take on a network (PRO-047, D-170). Codes as in the data model spec (DAT, G-06)."""

    FEED = ("static", "Static")
    CAROUSEL = ("carousel", "Carousel")
    REELS = ("reels", "Reels")
    REELS_TEST = ("trial_reels", "Reels test")
    SHORTS = ("shorts", "Shorts")
    LOFI = ("lofi", "Lo-fi")
    STORY = ("story", "Story")
    SCRIPT = ("script", "Script")
    ARTICLE = ("article", "Article")


# PRO-056: the formats each network allows (D-135, confirmed by Igor on 2026-12-22). Keep in step with the spec table.
ALLOWED_FORMATS = {
    Network.INSTAGRAM: {ContentFormat.FEED, ContentFormat.CAROUSEL, ContentFormat.REELS,
                        ContentFormat.REELS_TEST, ContentFormat.STORY},
    Network.FACEBOOK: {ContentFormat.FEED, ContentFormat.CAROUSEL, ContentFormat.REELS, ContentFormat.STORY},
    Network.TIKTOK: {ContentFormat.REELS, ContentFormat.REELS_TEST, ContentFormat.LOFI, ContentFormat.SCRIPT},
    Network.YOUTUBE: {ContentFormat.SHORTS, ContentFormat.SCRIPT},
    Network.LINKEDIN: {ContentFormat.FEED, ContentFormat.CAROUSEL, ContentFormat.ARTICLE},
    Network.WHATSAPP: {ContentFormat.FEED, ContentFormat.STORY},
    Network.TELEGRAM: {ContentFormat.FEED, ContentFormat.STORY},
    Network.TWITTER: {ContentFormat.FEED},
}


# D-126 (Igor, 2026-12-23: option 2 minutes): a client can undo her own approval for this long after it.
# Only an approval can be undone, never a request for changes, and only while no one else approved the version.
UNDO_WINDOW = dt.timedelta(minutes=2)
UNDO_COMMENT = "Undone by the client within the undo time."


def last_client_decision(approvals, version_number):
    """The last decision of the client on this version (approve, request changes or removal), or None."""
    decisions = [
        approval for approval in approvals
        if approval.stage == ApprovalStage.CLIENT and approval.version_number == version_number
    ]
    return decisions[-1] if decisions else None


def is_own_approval(approval, *, actor_user_id):
    """True when the approval was given by this signed-in person. Link visitors cannot undo (D-142, 11B)."""
    return actor_user_id is not None and approval.actor_user_id == actor_user_id


def check_network_formats(networks, content_format):
    """Refuse a format that a chosen network does not allow (PRO-056). Names the networks that refuse it."""
    refused = [network for network in networks if content_format not in ALLOWED_FORMATS[network]]
    if refused:
        raise DomainError(
            "The format {format} is not allowed on {networks}. Choose another format, or remove those networks.",
            format=content_format.label,
            networks=", ".join(network.label for network in refused),
        )


def network_formats_in_order(networks, network_formats, content_format=""):
    """The formats of each network as {network code: [format codes]}, in the order of the enums (PRO-047, D-170).

    A post from before D-170 has only one format: then every network has that one.
    """
    result = {}
    for network in Network:
        if network not in networks:
            continue
        chosen = network_formats.get(network.value) if network_formats else [content_format]
        result[network.value] = [item.value for item in ContentFormat if item.value in (chosen or [])]
    return result


def check_formats_by_network(formats_by_network):
    """Each network needs one format or more, and each format must be allowed on that network (PRO-047, PRO-056)."""
    empty = [Network(code).label for code, formats in formats_by_network.items() if not formats]
    if empty:
        raise DomainError("Choose at least one format for: {networks}.", networks=", ".join(empty))
    for item in ContentFormat:
        check_network_formats(
            [Network(code) for code, formats in formats_by_network.items() if item.value in formats], item
        )


def accounts_in_order(networks, network_accounts):
    """The accounts of each network as {network code: [account ids]}, only for the networks of the post (PRO-061)."""
    result = {}
    for network in Network:
        chosen = [str(account) for account in (network_accounts or {}).get(network.value) or []]
        if network in networks and chosen:
            result[network.value] = _unique_ids(chosen)
    return result


def main_format(formats_by_network):
    """The first format of the first network. Kept in `content_format` for old records and simple readers."""
    return ContentFormat(next(iter(formats_by_network.values()))[0])


class ApprovalStage(LabeledEnum):
    """Which approval stage a piece is in: the team's internal review, or the client's."""
    INTERNAL = ("internal", "Internal review")
    CLIENT = ("client", "Client")


class ApprovalMethod(LabeledEnum):
    """How an approval was given (PRO-043). Manual: the team recorded what the client said outside the platform."""

    PORTAL = ("portal", "Client portal")
    LINK = ("link", "Approval link")
    MANUAL = ("manual", "Recorded by the team")


class ApprovalDecision(LabeledEnum):
    """A decision on a version: approved, changes requested, or an approval removed."""
    APPROVED = ("approved", "Approved")
    CHANGES_REQUESTED = ("changes_requested", "Changes requested")
    # Recorded when the team confirms a change after client approval: earlier client approvals of
    # the same version stop counting from here on (PRO-024). The history keeps them.
    APPROVAL_REMOVED = ("approval_removed", "Approval removed")


@dataclass(frozen=True)
class VersionData:
    """What the client sees in one version (PRO-051, PRO-052). A blank title, format or networks
    means "as it is now", so a text-only change keeps the rest."""

    caption: str = ""
    cta: str = ""
    script: str = ""
    media_url: str = ""
    title: str = ""
    content_format: str = ""
    networks: tuple = ()
    # {network code: [format codes]} (PRO-047, D-170).
    network_formats: dict = field(default_factory=dict)
    # {network code: [ids of the client's accounts]} (PRO-061, D-186). None means "as it is now".
    network_accounts: dict | None = None


@dataclass(frozen=True)
class Version:
    """One version of a piece: its number, its data, and who created it."""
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
    method: str = ApprovalMethod.PORTAL.value
    recorded_by_user_id: object = None  # the team member, for a manual approval
    # Who decided through an approval link (POR-017): typed name, address, browser and the link. None otherwise.
    evidence: object = None
    # When it was recorded (set by the repository). Used only for the undo rule (D-126).
    decided_at: object = None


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
        """How many client approvals the piece needs, from its approval mode and the number of contacts."""
        if self.mode == CLIENT_APPROVAL_ALL:
            return max(1, self.contacts)
        if self.mode == CLIENT_APPROVAL_MINIMUM:
            return max(1, min(self.minimum, self.contacts))
        return 1


@dataclass(frozen=True)
class BoardDrop:
    """One drop on the board, as the person made it (states-events.md, Board moves)."""

    target_column_id: object
    target_column_name: str
    target_kind: ColumnKind
    from_column_name: str
    reason: str = ""
    when: object = None
    link: str = ""
    links: dict | None = None  # {account id: link}, when the post has several accounts (PRO-062)
    approver_ids: tuple = ()
    confirmed: bool = False


@dataclass(frozen=True)
class DomainEvent:
    """A fact that happened to a piece, with its name and data. The application writes it to the audit log."""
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


def _normalized_networks(networks):
    """Networks as Network members, without repeats, in the order given."""
    result = []
    for network in networks:
        member = Network(network)
        if member not in result:
            result.append(member)
    return result


def _with_what_the_client_sees(data, content):
    """Fill the blanks of a version with the piece's current title, format and networks."""
    networks = tuple(data.networks) or tuple(network.value for network in content.networks)
    chosen = data.network_formats
    if not chosen and not data.content_format:
        # Nothing said about formats: each network keeps its own, and a new network starts with the main one.
        chosen = {code: content.network_formats.get(code) or [content.content_format.value] for code in networks}
    formats = network_formats_in_order([Network(code) for code in networks], chosen, data.content_format)
    check_formats_by_network(formats)
    return replace(
        data,
        title=data.title or content.title,
        networks=networks,
        network_formats=formats,
        content_format=main_format(formats).value,
        network_accounts=accounts_in_order(
            [Network(code) for code in networks],
            content.network_accounts if data.network_accounts is None else data.network_accounts,
        ),
    )


def _unique_ids(ids):
    result = []
    for item in ids:
        if item not in result:
            result.append(item)
    return result


@dataclass
class Content:
    """A content piece with its versions, state and approvals. Its rules live here, not in the views."""
    organization_id: int
    client_id: int
    title: str
    networks: list
    client_approval_required: bool
    content_format: ContentFormat | None = None  # the main format, set from network_formats (D-170)
    network_formats: dict = field(default_factory=dict)
    network_accounts: dict = field(default_factory=dict)  # where it will be published (PRO-061)
    assignee_ids: list = field(default_factory=list)
    campaign_id: int | None = None
    # Internal fields (PRO-048): changing them never makes a version (PRO-051).
    card_text: str = ""
    art_reference: str = ""
    state: ContentState = ContentState.DRAFT
    versions: list = field(default_factory=list)
    approvals: list = field(default_factory=list)
    scheduled_for: object = None
    planned_for: object = None
    published_at: object = None
    published_url: str = ""
    published_links: dict = field(default_factory=dict)  # {account id: link} (PRO-062)
    publish_method: str = ""
    failure_reason: str = ""
    # The board column the card is in (DLV-034). None means Unset. The repository saves it.
    column_id: object = None
    id: int | None = None  # set by the repository when the piece is first saved
    _events: list = field(default_factory=list, repr=False)

    # --- creation ----------------------------------------------------------

    @classmethod
    def create(cls, *, first_version, created_by_user_id, **fields):
        """Build a new piece. The rules for a new post are checked here (PRO-015, PRO-046, PRO-049)."""
        if not fields.get("planned_for"):
            raise DomainError("Enter the planned date.")
        if not fields.get("networks"):
            raise DomainError("Choose at least one network.")
        if not fields.get("assignee_ids"):
            raise DomainError("Choose at least one person responsible.")
        fields["networks"] = _normalized_networks(fields["networks"])
        fields["assignee_ids"] = _unique_ids(fields["assignee_ids"])
        content = cls(**fields)
        only_format = ContentFormat(content.content_format).value if content.content_format else ""
        content.network_formats = network_formats_in_order(content.networks, content.network_formats, only_format)
        check_formats_by_network(content.network_formats)
        content.content_format = main_format(content.network_formats)
        content.network_accounts = accounts_in_order(content.networks, content.network_accounts)
        first_version = _with_what_the_client_sees(first_version, content)
        content.versions.append(Version(number=1, data=first_version, created_by_user_id=created_by_user_id))
        content._emit("content.created", {"title": content.title, "client_id": str(content.client_id)})
        return content

    # --- read helpers ------------------------------------------------------

    @property
    def latest_version(self):
        """The newest version of the piece."""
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
        data = _with_what_the_client_sees(data, self)
        self.title = data.title
        self.network_formats = data.network_formats
        self.network_accounts = data.network_accounts
        self.content_format = ContentFormat(data.content_format)
        self.networks = [Network(network) for network in data.networks]
        number = len(self.versions) + 1
        self.versions.append(Version(number=number, data=data, created_by_user_id=created_by_user_id))
        self._emit("content.version_added", {"number": number})

        if new_state != self.state:
            self._change_state(new_state, comment="Content edited; a new review is needed.")

    def update_internal(self, *, assignee_ids, campaign_id, card_text, art_reference):
        """Save the internal fields (PRO-048, PRO-051). No version and no state change: the client never sees them."""
        assignee_ids = _unique_ids(assignee_ids)
        if not assignee_ids:
            raise DomainError("Choose at least one person responsible.")
        updates = {
            "assignee_ids": assignee_ids,
            "campaign_id": campaign_id,
            "card_text": card_text,
            "art_reference": art_reference,
        }
        def differs(name, value):
            """True when this field's value changes. Assignees are compared as sets."""
            if name == "assignee_ids":
                return sorted(getattr(self, name)) != sorted(value)
            return getattr(self, name) != value

        changed = [name for name, value in updates.items() if differs(name, value)]
        for name in changed:
            setattr(self, name, updates[name])
        if changed:
            self._emit("content.details_changed", {"fields": changed})

    def move_to(self, target):
        """A manual move between the early stages (see MANUAL_MOVES)."""
        ensure_manual_move(self.state, target)
        self._change_state(target)

    # --- board (free drag, PRO-034 to PRO-042) -----------------------------

    def move_on_board(self, drop, *, actor_user_id, now, policy=None):
        """One drop on the board. The rules per target are in states-events.md (Board moves).

        Each step is the same method the piece page uses, so the rules match. A drop that breaks a rule raises
        DomainError (or ConfirmationRequired) and the caller saves nothing.
        """
        if self.state == ContentState.PUBLISHED and drop.target_kind is not ColumnKind.APPROVED:
            raise DomainError("A published post can only go back to Approved.")
        previous = self.state
        handlers = {
            ColumnKind.WORK: self._drop_to_work,
            ColumnKind.CLIENT_APPROVAL: self._drop_to_client_approval,
            ColumnKind.ADJUSTMENT: self._drop_to_adjustment,
            ColumnKind.APPROVED: self._drop_to_approved,
            ColumnKind.SCHEDULED: self._drop_to_scheduled,
            ColumnKind.PUBLISHED: self._drop_to_published,
        }
        handlers[drop.target_kind](drop, actor_user_id=actor_user_id, now=now, policy=policy)
        # The card sits in the column of its state. A drop that ends in another state (for example Aprovado
        # with one of two approvals still missing, which stays in client review) leaves the column to follow the
        # state when the repository saves it (DLV-034).
        if KIND_FOR_STATE[self.state] is drop.target_kind:
            self.column_id = drop.target_column_id
        self._emit("content.moved", {
            "from_column": drop.from_column_name,
            "to_column": drop.target_column_name,
            "from_state": previous.value,
            "to_state": self.state.value,
            "reason": (drop.reason or "").strip(),
        })

    def _drop_to_work(self, drop, *, actor_user_id, **_):
        if self.state in WORK_STATES:
            return  # work to work: the state does not change
        self._unschedule_for_board()
        self._release_client_approval(drop, actor_user_id)
        self._change_state(ContentState.IN_PRODUCTION, comment=drop.reason)

    def _drop_to_client_approval(self, drop, *, actor_user_id, policy, **_):
        if not self.client_approval_required:
            raise DomainError("This client does not need approval. Move the post to Approved instead.")
        if self.state == ContentState.CLIENT_REVIEW:
            return
        self._unschedule_for_board()
        self._release_client_approval(drop, actor_user_id)
        self._to_internal_review(drop.reason)
        # The internal approval of the drop (PRO-038); the client review follows from the rule of the client.
        self.decide_internal(approve=True, comment=drop.reason, actor_user_id=actor_user_id, policy=policy)

    def _drop_to_adjustment(self, drop, *, actor_user_id, **_):
        _require_text(drop.reason, MOVE_REASON_REQUIRED)
        self._unschedule_for_board()
        was_waiting_or_approved = self.state in (ContentState.CLIENT_REVIEW, ContentState.APPROVED)
        self._release_client_approval(drop, actor_user_id)
        if was_waiting_or_approved:
            # PRO-040: the team records the client's request for changes on the current version.
            self._record_approval(
                ApprovalStage.CLIENT, False, drop.reason, None,
                method=ApprovalMethod.MANUAL.value, recorded_by_user_id=actor_user_id,
            )
        self._change_state(ContentState.CHANGES_REQUESTED, comment=drop.reason.strip())

    def _drop_to_approved(self, drop, *, actor_user_id, policy, **_):
        _require_text(drop.reason, MOVE_REASON_REQUIRED)
        if self.state == ContentState.PUBLISHED:
            self.undo_publish(reason=drop.reason)  # PRO-025, the undo publication
            return
        self._unschedule_for_board()
        if self.state == ContentState.APPROVED:
            return
        if not self.client_approval_required:
            self._to_internal_review(drop.reason)
            self.decide_internal(approve=True, comment=drop.reason, actor_user_id=actor_user_id, policy=policy)
            return
        if not drop.approver_ids:
            raise DomainError("Choose the client people who approved outside the platform.")
        if self.state != ContentState.CLIENT_REVIEW:
            self._to_internal_review(drop.reason)
            self.decide_internal(approve=True, comment=drop.reason, actor_user_id=actor_user_id, policy=policy)
        self.approve_by_hand(drop.approver_ids, recorded_by_user_id=actor_user_id, reason=drop.reason, policy=policy)

    def _drop_to_scheduled(self, drop, *, now, **_):
        if self.state == ContentState.SCHEDULED:
            return
        if self.state not in (ContentState.APPROVED, ContentState.FAILED):
            raise DomainError("Only an approved post can be scheduled.")
        self.schedule(drop.when, now=now)

    def _drop_to_published(self, drop, *, now, **_):
        if self.state == ContentState.PUBLISHED:
            return
        self._proof_links(drop.link, drop.links)  # a missing link is said before anything else
        if self.state not in (ContentState.APPROVED, ContentState.SCHEDULED, ContentState.FAILED):
            raise DomainError("Only an approved post can be published.")
        if self.state == ContentState.APPROVED:
            self._change_state(ContentState.SCHEDULED, scheduled_for=now, failure_reason="")
        self.mark_published(now=now, url=drop.link, links=drop.links)

    def approve_by_hand(self, approver_user_ids, *, recorded_by_user_id, reason, policy=None):
        """The team records the approvals the client gave outside the platform (PRO-039, G-03).

        Each person counts once. The piece is approved when the client's rule is met; until then it waits
        for the others, as in decide_client.
        """
        if self.state != ContentState.CLIENT_REVIEW:
            raise DomainError("This content is not waiting for your approval.")
        _require_text(reason, "Write where the approval came from, for example WhatsApp.")
        for user_id in _unique_ids(approver_user_ids):
            if user_id in self.client_approvers():
                raise DomainError("This person already approved this version.")
            self._record_approval(
                ApprovalStage.CLIENT, True, reason.strip(), user_id,
                method=ApprovalMethod.MANUAL.value, recorded_by_user_id=recorded_by_user_id,
            )
        policy = policy or ClientApprovalPolicy()
        approvers = len(self.client_approvers())
        needed = policy.approvals_needed()
        if approvers >= needed:
            self._change_state(
                ContentState.APPROVED,
                comment=reason.strip(),
                via=ApprovalMethod.MANUAL.value,
                by_user_id=recorded_by_user_id,
            )
        else:
            self._emit(
                "content.client_approval_recorded",
                {"version": self.latest_version.number, "approvals": approvers, "needed": needed},
            )

    def _unschedule_for_board(self):
        if self.state == ContentState.SCHEDULED:
            self.unschedule()  # PRO-042: a drop out of Programado unschedules first

    def _to_internal_review(self, reason):
        if self.state != ContentState.INTERNAL_REVIEW:
            self._change_state(ContentState.INTERNAL_REVIEW, comment=(reason or "").strip())

    def _release_client_approval(self, drop, actor_user_id):
        """PRO-042: a drop that takes an approved version out of approval needs the person's confirmation."""
        if not self.client_approvers():
            return
        if not drop.confirmed:
            raise ConfirmationRequired(
                "The client already approved this version. Confirm the move: the approval is removed "
                "and the piece goes back to internal review."
            )
        self.remove_client_approval(reason=drop.reason or BOARD_MOVE_REASON, actor_user_id=actor_user_id)

    # --- approvals ---------------------------------------------------------

    def decide_internal(self, *, approve, comment, actor_user_id, policy=None):
        """Apply an internal review decision. Only allowed in internal review; a policy may refuse the actor."""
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
        for index, approval in enumerate(self.approvals):
            if approval.stage != ApprovalStage.CLIENT or approval.version_number != number:
                continue
            if approval.decision == ApprovalDecision.APPROVAL_REMOVED:
                counting = set()
            elif approval.decision == ApprovalDecision.APPROVED and approval.actor_user_id is not None:
                counting.add(approval.actor_user_id)
            elif approval.decision == ApprovalDecision.APPROVED and approval.method == ApprovalMethod.LINK.value:
                # An approval through a link has no account; each one counts once, by its place in the history.
                counting.add(("link", index))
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

    def decide_client(self, *, approve, comment, actor_user_id, policy=None, evidence=None):
        """One person of the client approves or asks for changes.

        A request for changes from anyone sends the piece back to production at once. An approval
        counts once per person; the piece is approved when enough people have approved the current
        version (the policy), and waits for the others until then. A decision through an approval
        link (`evidence` given, POR-015 to POR-017) has no account and is recorded as method `link`.
        """
        if self.state != ContentState.CLIENT_REVIEW:
            raise DomainError("This content is not waiting for your approval.")
        method = ApprovalMethod.LINK.value if evidence is not None else ApprovalMethod.PORTAL.value
        if not approve:
            _require_text(comment, "Explain the changes you need.")
            self._record_approval(
                ApprovalStage.CLIENT, approve, comment, actor_user_id, method=method, evidence=evidence
            )
            self._change_state(
                ContentState.CHANGES_REQUESTED,
                comment=comment,
                via=method,
                by_user_id=actor_user_id,
                typed_name=(evidence or {}).get("typed_name"),
            )
            return

        if actor_user_id is not None and actor_user_id in self.client_approvers():
            raise DomainError("You already approved this version.")
        self._record_approval(
            ApprovalStage.CLIENT, approve, comment, actor_user_id, method=method, evidence=evidence
        )
        policy = policy or ClientApprovalPolicy()
        approvers = len(self.client_approvers())
        needed = policy.approvals_needed()
        if approvers >= needed:
            self._change_state(
                ContentState.APPROVED,
                comment=comment,
                via=method,
                by_user_id=actor_user_id,
                typed_name=(evidence or {}).get("typed_name"),
            )
        else:
            self._emit(
                "content.client_approval_recorded",
                {"version": self.latest_version.number, "approvals": approvers, "needed": needed},
            )

    # --- scheduling and publishing ----------------------------------------

    def schedule(self, when, *, now):
        """Schedule the piece for `when`, which must be set. `now` is the current time."""
        if when is None:
            raise DomainError("Enter the publishing date.")
        if when <= now:
            raise DomainError("The publishing date must be in the future.")
        self._change_state(ContentState.SCHEDULED, scheduled_for=when, failure_reason="")

    def unschedule(self):
        """Take a scheduled piece back to approved."""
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
            ContentState.APPROVED, comment=reason.strip(), published_at=None, published_url="",
            published_links={}, publish_method="",
        )

    def _proof_links(self, url, links):
        """(main link, {account id: link}). A post with several accounts needs one link for each (PRO-062, D-193);
        with one account, or none registered, it needs one link."""
        accounts = [account for chosen in self.network_accounts.values() for account in chosen]
        given = {str(account): link.strip() for account, link in (links or {}).items() if link and link.strip()}
        if len(accounts) > 1:
            if set(given) - set(accounts):
                raise DomainError("Unknown social network account.")
            if len(given) < len(accounts):
                raise DomainError("Enter the link to the published post on each account.")
            return given[accounts[0]], {account: given[account] for account in accounts}
        # Decided 2026-11-16 (TD-S6, answer 7A): a manual publication always keeps the link as proof.
        if not url or not url.strip():
            raise DomainError("Enter the link to the published post.")
        return url.strip(), {account: url.strip() for account in accounts}

    def mark_published(self, *, now, url="", links=None, method=PUBLISH_METHOD_MANUAL):
        """The team posted the piece. The links are kept as proof; the method says how (INT-010).

        Only the manual method exists until the network integrations do (INT-010, PROPOSAL).
        """
        if method != PUBLISH_METHOD_MANUAL:
            raise DomainError(f"Unknown publish method: {method}")
        main_link, links = self._proof_links(url, links)
        self._change_state(
            ContentState.PUBLISHED,
            published_at=now,
            published_url=main_link,
            published_links=links,
            publish_method=method,
        )

    def undo_client_approval(self, *, actor_user_id, now):
        """Undo this person's own approval of the current version, inside UNDO_WINDOW (D-126)."""
        if self.state not in (ContentState.CLIENT_REVIEW, ContentState.APPROVED):
            raise DomainError("There is no approval of this post to undo.")
        number = self.latest_version.number
        mine = last_client_decision(self.approvals, number)
        if (mine is None or mine.decision != ApprovalDecision.APPROVED
                or not is_own_approval(mine, actor_user_id=actor_user_id)):
            raise DomainError("You can only undo your own approval of this post.")
        if mine.decided_at is None or now - mine.decided_at > UNDO_WINDOW:
            raise DomainError("The time to undo this approval has passed. Ask the team to change the post.")
        if len(self.client_approvers()) > 1:
            raise DomainError("Other people already approved this post. Ask the team to change it.")
        self.approvals.append(Approval(
            version_number=number,
            stage=ApprovalStage.CLIENT,
            decision=ApprovalDecision.APPROVAL_REMOVED,
            comment=UNDO_COMMENT,
            actor_user_id=actor_user_id,
            method=mine.method,
            evidence=mine.evidence,
        ))
        self._emit("content.client_approval_undone", {"version": number})
        if self.state == ContentState.APPROVED:
            self._change_state(ContentState.CLIENT_REVIEW, comment=UNDO_COMMENT, via=mine.method)

    def check_deletable(self):
        """A scheduled or published piece cannot be deleted; the team undoes that first (PRO-016, PRO-025)."""
        if self.state == ContentState.SCHEDULED:
            raise DomainError("A scheduled post cannot be deleted. Unschedule it first.")
        if self.state == ContentState.PUBLISHED:
            raise DomainError("A published post cannot be deleted. Undo the publication first.")

    def deletion_facts(self, *, deleted_by_user_id, when):
        """The facts kept with the canceled tasks, so the reason shows what we knew (Igor, 2026-12-23)."""
        return {
            "post_title": self.title,
            "client_id": str(self.client_id),
            "networks": [getattr(network, "value", network) for network in self.networks],
            "content_format": getattr(self.content_format, "value", self.content_format),
            "network_formats": self.network_formats,
            "planned_for": self.planned_for.isoformat() if self.planned_for else "",
            "state": getattr(self.state, "value", self.state),
            "versions": len(self.versions),
            "approvals": len(self.approvals),
            "deleted_by_user_id": str(deleted_by_user_id) if deleted_by_user_id is not None else None,
            "deleted_at": when.isoformat(),
        }

    def mark_deleted(self, *, deleted_by_user_id, when):
        self._emit("content.deleted", {"by": str(deleted_by_user_id), "at": when.isoformat()})

    def mark_failed(self, reason):
        """A failure stays visible as failed. It is never recorded as published."""
        _require_text(reason, "Describe the publishing failure.")
        self._change_state(ContentState.FAILED, comment=reason, failure_reason=reason)

    # --- internals ---------------------------------------------------------

    def _change_state(self, target, *, comment="", via=None, by_user_id=None, typed_name=None, **fields):
        """`via` says how a client decision was given (portal, link or manual), for NTF-016."""
        ensure_transition(self.state, target)
        previous = self.state
        self.state = target
        for name, value in fields.items():
            setattr(self, name, value)
        data = {"from": previous.value, "to": target.value, "comment": comment}
        if via is not None:
            by = str(by_user_id) if by_user_id is not None else None  # the audit trail stores JSON
            data.update({"via": via, "by_user_id": by, "typed_name": typed_name or ""})
        self._emit("content.state_changed", data)

    def _record_approval(
        self, stage, approve, comment, actor_user_id, *, method=ApprovalMethod.PORTAL.value,
        recorded_by_user_id=None, evidence=None,
    ):
        decision = ApprovalDecision.APPROVED if approve else ApprovalDecision.CHANGES_REQUESTED
        approval = Approval(
            version_number=self.latest_version.number,
            stage=stage,
            decision=decision,
            comment=comment,
            actor_user_id=actor_user_id,
            method=method,
            recorded_by_user_id=recorded_by_user_id,
            evidence=evidence,
        )
        self.approvals.append(approval)
        self._emit(
            "content.approval_recorded",
            {
                "stage": stage.value,
                "decision": decision.value,
                "version": approval.version_number,
                "method": method,
            },
        )

    def _emit(self, name, data):
        self._events.append(DomainEvent(name=name, data=data))
