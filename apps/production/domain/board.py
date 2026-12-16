"""Board columns: the standard set, the kind of each column, and where a card goes for its state (DLV-030).

Source of truth: specs/modules/production-approval.md (PRO-026, PRO-027) and specs/technical/states-events.md
(Board columns). Plain data, no Django imports.

A column's kind decides the technical state of its cards. The column is the label the team sees; the
technical state stays underneath (G-02). Column names are not here: the web layer translates the standard
ones and shows the names an agency typed as typed.
"""

from apps.core.enums import LabeledEnum

from .states import ContentState


class ColumnKind(LabeledEnum):
    WORK = ("work", "Work")
    CLIENT_APPROVAL = ("client_approval", "Client approval")
    ADJUSTMENT = ("adjustment", "Adjustment")
    APPROVED = ("approved", "Approved")
    SCHEDULED = ("scheduled", "Scheduled")
    PUBLISHED = ("published", "Published")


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
