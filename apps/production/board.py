"""Board columns for an organization (DLV-030): create the standard set, and choose the column of a card.

Rules: production-approval.md (PRO-026 to PRO-028), states-events.md (Board columns), G-02.
The pure rules live in domain/board.py; this module reads and writes the columns.
"""

from django.utils import timezone

from .domain.board import DEFAULT_KEY_FOR_STATE, KIND_FOR_STATE, STANDARD_COLUMNS, ColumnKind
from .models import BoardColumn


def ensure_standard_columns(organization_id):
    """Create the 12 standard columns for an organization that has no columns yet (PRO-026).

    Only when it has none: a column the owner removed stays removed until "Restore standard columns" (PRO-031).
    Returns the active standard columns by key.
    """
    if not BoardColumn.objects.filter(organization_id=organization_id).exists():
        BoardColumn.objects.bulk_create(
            BoardColumn(
                organization_id=organization_id,
                standard_key=key,
                kind=kind.value,
                position=position,
            )
            for position, (key, kind) in enumerate(STANDARD_COLUMNS)
        )
    return {
        column.standard_key: column
        for column in BoardColumn.objects.filter(organization_id=organization_id, archived_at__isnull=True)
        if column.standard_key
    }


def column_id_for(organization_id, state, current_column_id=None):
    """The column a card belongs in, for its technical state (PRO-027).

    A card in an active work column stays there while its state is still a work state, so moves between work
    states do not move it on the board. Otherwise it goes to the standard column of its state. If that column
    was removed, the card is Unset (None), as PRO-030 says.
    """
    columns = ensure_standard_columns(organization_id)
    if current_column_id:
        current = BoardColumn.objects.filter(
            pk=current_column_id, organization_id=organization_id, archived_at__isnull=True
        ).first()
        if current and current.kind == ColumnKind.WORK.value and KIND_FOR_STATE[state] is ColumnKind.WORK:
            return current.pk
    target = columns.get(DEFAULT_KEY_FOR_STATE[state])
    return target.pk if target else None


def archive_column(column):
    """Remove a column: it is kept with its history, and its cards become Unset (PRO-028, PRO-030)."""
    column.archived_at = timezone.now()
    column.save(update_fields=["archived_at"])
    column.items.update(column=None)
