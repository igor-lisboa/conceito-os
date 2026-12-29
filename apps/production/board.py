"""Board columns for an organization (DLV-030): create the standard set, and choose the column of a card.

Rules: production-approval.md (PRO-026 to PRO-028), states-events.md (Board columns), G-02.
The pure rules live in domain/board.py; this module reads and writes the columns.
"""

from django.utils import timezone

from apps.accounts.roles import Role
from apps.clients.models import ClientAccess

from .domain.board import (
    DEFAULT_KEY_FOR_STATE,
    KIND_FOR_STATE,
    NEEDS_APPROVER,
    NEEDS_SCHEDULER,
    STANDARD_COLUMNS,
    ColumnKind,
    needs_for,
)
from .domain.states import ContentState
from .models import BoardColumn


def drop_targets(state, current_column_id, columns, *, can_edit, can_approve, can_schedule):
    """The columns a card in this state may be dropped into by this viewer (PRO-035, states-events.md Board moves).

    The page offers only these; the service checks every drop again. `columns` are the board's active columns.
    """
    if not can_edit:
        return []
    kinds = {column.pk: ColumnKind(column.kind) for column in columns}
    source_kind = kinds.get(current_column_id) or KIND_FOR_STATE[ContentState(state)]
    result = []
    for column in columns:
        target_kind = kinds[column.pk]
        if column.pk == current_column_id:
            continue
        if state == ContentState.PUBLISHED.value and target_kind is not ColumnKind.APPROVED:
            continue
        needs = needs_for(source_kind, target_kind)
        if NEEDS_APPROVER in needs and not can_approve:
            continue
        if NEEDS_SCHEDULER in needs and not can_schedule:
            continue
        result.append(column)
    return result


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


def client_approver_choices(organization_id, client_id):
    """The client's own people who can be picked as approvers of a drop into Aprovado (PRO-039).

    Returns (user id, email) pairs, in email order.
    """
    return approver_choices_by_client(organization_id, [client_id])[client_id]


def approver_choices_by_client(organization_id, client_ids):
    """{client: the pairs of client_approver_choices}, in one query, for the board."""
    accesses = (
        ClientAccess.objects.filter(
            organization_id=organization_id,
            client_id__in=client_ids,
            membership__role=Role.CLIENT.value,
            membership__deleted_at__isnull=True,
        )
        .select_related("membership__user")
        .order_by("membership__user__email")
    )
    seen = {client_id: {} for client_id in client_ids}
    for access in accesses:
        user = access.membership.user
        seen[access.client_id].setdefault(user.pk, user.email)
    return {client_id: list(people.items()) for client_id, people in seen.items()}


def archive_column(column):
    """Remove a column: it is kept with its history, and its cards become Unset (PRO-028, PRO-030)."""
    column.archived_at = timezone.now()
    column.save(update_fields=["archived_at"])
    column.items.update(column=None)
