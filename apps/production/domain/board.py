"""Board columns: the standard set, the kind of each column, and where a card goes for its state (DLV-030).

Source of truth: specs/modules/production-approval.md (PRO-026, PRO-027) and specs/technical/states-events.md
(Board columns). Plain data, no Django imports.

A column's kind decides the technical state of its cards. The column is the label the team sees; the
technical state stays underneath (G-02). Column names are not here: the web layer translates the standard
ones and shows the names an agency typed as typed.
"""

from dataclasses import dataclass

from apps.core.enums import LabeledEnum

from .states import ContentState


class ColumnKind(LabeledEnum):
    """The kind of a board column. Rules check the kind, not the column's name (PRO-026)."""
    WORK = ("work", "Work")
    CLIENT_APPROVAL = ("client_approval", "Client approval")
    ADJUSTMENT = ("adjustment", "Adjustment")
    APPROVED = ("approved", "Approved")
    SCHEDULED = ("scheduled", "Scheduled")
    PUBLISHED = ("published", "Published")


@dataclass(frozen=True)
class ColumnRef:
    """A column of a board, as the application needs it: its id, the name the log keeps, and its kind."""

    id: object
    name: str
    kind: ColumnKind
    archived: bool = False


# PRO-026: the 12 standard columns, in this order: key, kind.
STANDARD_COLUMNS = (
    ("cronograma", ColumnKind.WORK),
    ("revisao_copy", ColumnKind.WORK),
    ("copia_aprovada", ColumnKind.WORK),
    ("gravacao", ColumnKind.WORK),
    ("edicao", ColumnKind.WORK),
    ("design", ColumnKind.WORK),
    ("revisao", ColumnKind.WORK),
    ("aprovacao", ColumnKind.CLIENT_APPROVAL),
    ("ajuste", ColumnKind.ADJUSTMENT),
    ("aprovado", ColumnKind.APPROVED),
    ("programado", ColumnKind.SCHEDULED),
    ("publicado", ColumnKind.PUBLISHED),
)

# Which standard column a card lands in for each technical state, when it has no column yet.
# Work states: draft and planned start in Cronograma; in production in Gravação; internal review in Revisão.
# These three are Claude's call (G-42): the spec only fixes the kind, not the work column.
DEFAULT_KEY_FOR_STATE = {
    ContentState.DRAFT: "cronograma",
    ContentState.PLANNED: "cronograma",
    ContentState.IN_PRODUCTION: "gravacao",
    ContentState.INTERNAL_REVIEW: "revisao",
    ContentState.CLIENT_REVIEW: "aprovacao",
    ContentState.CHANGES_REQUESTED: "ajuste",
    ContentState.FAILED: "ajuste",  # "Publishing failed" goes to Ajuste (D-85, G-38)
    ContentState.APPROVED: "aprovado",
    ContentState.SCHEDULED: "programado",
    ContentState.PUBLISHED: "publicado",
}

# The kind each state belongs to. A card whose state belongs to its column's kind keeps its column.
KIND_FOR_STATE = {
    ContentState.DRAFT: ColumnKind.WORK,
    ContentState.PLANNED: ColumnKind.WORK,
    ContentState.IN_PRODUCTION: ColumnKind.WORK,
    ContentState.INTERNAL_REVIEW: ColumnKind.WORK,
    ContentState.CLIENT_REVIEW: ColumnKind.CLIENT_APPROVAL,
    ContentState.CHANGES_REQUESTED: ColumnKind.ADJUSTMENT,
    ContentState.FAILED: ColumnKind.ADJUSTMENT,
    ContentState.APPROVED: ColumnKind.APPROVED,
    ContentState.SCHEDULED: ColumnKind.SCHEDULED,
    ContentState.PUBLISHED: ColumnKind.PUBLISHED,
}


def key_for_state(state, current_key=None):
    """The standard column key a card in `state` belongs in.

    A card already in a work column stays there when its state is still a work state, so moving
    between work states does not move the card on the board.
    """
    if current_key and KIND_FOR_STATE[state] is ColumnKind.WORK:
        if current_key in {key for key, kind in STANDARD_COLUMNS if kind is ColumnKind.WORK}:
            return current_key
    return DEFAULT_KEY_FOR_STATE[state]


# What a person must hold to drop a card from one kind of column into another (PRO-035, G-04, G-05, G-33).
# Creatives and freelancers move between work columns, and from Ajuste back to work to do the adjustment.
# Anything else into or out of a non-work column needs an approver (APPROVE_INTERNAL: owner and account
# manager). A drop into Programado or Publicado also needs SCHEDULE_CONTENT.
NEEDS_APPROVER = "approver"
NEEDS_SCHEDULER = "scheduler"


def needs_for(source_kind, target_kind):
    """The capabilities a drop needs, as a frozenset of NEEDS_* names. Empty means any editor may do it."""
    if source_kind is ColumnKind.WORK and target_kind is ColumnKind.WORK:
        return frozenset()
    if source_kind is ColumnKind.ADJUSTMENT and target_kind is ColumnKind.WORK:
        return frozenset()
    needs = {NEEDS_APPROVER}
    if target_kind in (ColumnKind.SCHEDULED, ColumnKind.PUBLISHED):
        needs.add(NEEDS_SCHEDULER)
    return frozenset(needs)


# The technical state a card takes when it is dropped into a column of each kind (states-events.md, Board moves).
# A work column keeps a card that is already in a work state where it is (see KIND_FOR_STATE).
STATE_FOR_KIND = {
    ColumnKind.WORK: ContentState.IN_PRODUCTION,
    ColumnKind.CLIENT_APPROVAL: ContentState.CLIENT_REVIEW,
    ColumnKind.ADJUSTMENT: ContentState.CHANGES_REQUESTED,
    ColumnKind.APPROVED: ContentState.APPROVED,
    ColumnKind.SCHEDULED: ContentState.SCHEDULED,
    ColumnKind.PUBLISHED: ContentState.PUBLISHED,
}
