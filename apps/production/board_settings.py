"""Column settings of the board, for the owner (DLV-031, PRO-028 to PRO-031, G-02).

Rules: only work columns can be removed; the rule columns (Aprovação, Ajuste, Aprovado, Programado) can be renamed
and reordered but never removed; Publicado cannot change at all; at least one work column always remains.
Removing a column keeps it with its history and sends its cards to Unset. Every change is audited.
"""

from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from django.utils.translation import pgettext_lazy

from apps.accounts.permissions import Capability, require_capability
from apps.core.audit import record_event
from apps.core.exceptions import DomainError, NotFound

from .board import ensure_standard_columns
from .domain.board import STANDARD_COLUMNS, ColumnKind
from .models import BoardColumn

BOARD_COLUMN_ADDED = "board_column.added"
BOARD_COLUMN_RENAMED = "board_column.renamed"
BOARD_COLUMN_MOVED = "board_column.moved"
BOARD_COLUMN_REMOVED = "board_column.removed"
BOARD_COLUMNS_RESTORED = "board_columns.restored"

NAME_MAX = 40
PUBLISHED = ColumnKind.PUBLISHED.value
WORK = ColumnKind.WORK.value
RULE_KINDS = {ColumnKind.CLIENT_APPROVAL.value, ColumnKind.ADJUSTMENT.value, ColumnKind.APPROVED.value,
              ColumnKind.SCHEDULED.value}


def active_columns(organization_id):
    """The columns the board shows, in order."""
    ensure_standard_columns(organization_id)
    columns = BoardColumn.objects.filter(organization_id=organization_id, archived_at__isnull=True)
    return list(columns.order_by("position"))


def _clean_name(name):
    cleaned = (name or "").strip()
    if not cleaned:
        raise DomainError("A column needs a name.")
    if len(cleaned) > NAME_MAX:
        raise DomainError(f"A column name can have at most {NAME_MAX} characters.")
    return cleaned


def _audit(membership, action, column, metadata):
    record_event(
        organization=membership.organization, actor=membership.user, action=action, entity=column, metadata=metadata,
    )


def _column_in(membership, column_id):
    column = BoardColumn.objects.filter(organization=membership.organization, pk=column_id).first()
    if column is None or column.archived_at is not None:
        raise NotFound("Column not found.")
    return column


def _name_of(column):
    return column.name or column.standard_key


# Names of the standard columns for the screen (translated at the edge, DLV-034).
STANDARD_LABELS = {
    "cronograma": pgettext_lazy("board column", "Schedule"),
    "revisao_copy": _("Copy review"),
    "copia_aprovada": _("Approved copy"),
    "gravacao": _("Recording"),
    "edicao": _("Editing"),
    "design": _("Design"),
    "revisao": _("Review"),
    "aprovacao": _("Client approval"),
    "ajuste": _("Adjustment"),
    "aprovado": _("Approved"),
    "programado": _("Scheduled"),
    "publicado": _("Published"),
}


def column_label(column):
    """The name the team sees: the name an agency typed, or the translated name of a standard column."""
    if column.name:
        return column.name
    return str(STANDARD_LABELS.get(column.standard_key, column.standard_key))


@transaction.atomic
def add_column(membership, name):
    """A new column is always a work column, placed at the end (G-02)."""
    require_capability(membership, Capability.EDIT_BOARD_COLUMNS)
    name = _clean_name(name)
    columns = active_columns(membership.organization_id)
    # Publicado stays last, so the new work column goes just before it (G-02).
    position = columns[-1].position if columns and columns[-1].kind == PUBLISHED else (
        columns[-1].position + 1 if columns else 0)
    for column in columns:
        if column.position >= position:
            column.position += 1
            column.save(update_fields=["position"])
    column = BoardColumn.objects.create(
        organization=membership.organization, name=name, kind=WORK, position=position,
    )
    _audit(membership, BOARD_COLUMN_ADDED, column, {"name": name})
    return column


@transaction.atomic
def rename_column(membership, column_id, name):
    require_capability(membership, Capability.EDIT_BOARD_COLUMNS)
    column = _column_in(membership, column_id)
    if column.kind == PUBLISHED:
        raise DomainError("Published cannot be changed.")
    name = _clean_name(name)
    if name == column_label(column):  # a standard name stays translated until someone really changes it
        return column
    before = _name_of(column)
    column.name = name
    column.save(update_fields=["name"])
    _audit(membership, BOARD_COLUMN_RENAMED, column, {"from": before, "to": name})
    return column


@transaction.atomic
def move_column(membership, column_id, direction):
    """Swap a column with its neighbour. direction is "up" or "down"."""
    require_capability(membership, Capability.EDIT_BOARD_COLUMNS)
    column = _column_in(membership, column_id)
    if column.kind == PUBLISHED:
        raise DomainError("Published cannot be moved.")
    columns = active_columns(membership.organization_id)
    index = next(i for i, c in enumerate(columns) if c.pk == column.pk)
    neighbour_index = index - 1 if direction == "up" else index + 1
    if not 0 <= neighbour_index < len(columns):
        return column
    neighbour = columns[neighbour_index]
    if neighbour.kind == PUBLISHED:
        raise DomainError("Published stays last.")
    column.position, neighbour.position = neighbour.position, column.position
    column.save(update_fields=["position"])
    neighbour.save(update_fields=["position"])
    _audit(membership, BOARD_COLUMN_MOVED, column, {"direction": direction, "name": _name_of(column)})
    return column


@transaction.atomic
def remove_column(membership, column_id):
    """Remove a work column. Its cards become Unset; the column is kept with its history (PRO-030)."""
    require_capability(membership, Capability.EDIT_BOARD_COLUMNS)
    column = _column_in(membership, column_id)
    if column.kind != WORK:
        raise DomainError("Only work columns can be removed.")
    work_left = [c for c in active_columns(membership.organization_id) if c.kind == WORK and c.pk != column.pk]
    if not work_left:
        raise DomainError("At least one work column must remain.")
    cards = column.items.count()
    column.archived_at = timezone.now()
    column.save(update_fields=["archived_at"])
    column.items.update(column=None)
    _audit(membership, BOARD_COLUMN_REMOVED, column, {"name": _name_of(column), "cards_unset": cards})
    return column


@transaction.atomic
def restore_standard_columns(membership):
    """Bring the standard set back in its standard order. Custom work columns stay, after the standard ones."""
    require_capability(membership, Capability.EDIT_BOARD_COLUMNS)
    ensure_standard_columns(membership.organization_id)
    standard = {c.standard_key: c for c in BoardColumn.objects.filter(
        organization=membership.organization, standard_key__in=[key for key, _kind in STANDARD_COLUMNS])}
    for key, kind in STANDARD_COLUMNS:
        column = standard.get(key)
        if column is None:
            column = BoardColumn.objects.create(organization=membership.organization, standard_key=key,
                                                kind=kind.value, position=0)
            standard[key] = column
        column.archived_at = None
        column.save(update_fields=["archived_at"])
    custom = list(BoardColumn.objects.filter(organization=membership.organization, standard_key="",
                                             archived_at__isnull=True).order_by("position"))
    ordered = [standard[key] for key, _kind in STANDARD_COLUMNS]
    # Custom work columns go before Publicado, so the standard order of the last column is kept.
    publicado = ordered[-1]
    ordered = ordered[:-1] + custom + [publicado]
    for position, column in enumerate(ordered):
        if column.position != position:
            column.position = position
            column.save(update_fields=["position"])
    _audit(membership, BOARD_COLUMNS_RESTORED, membership.organization, {"columns": len(ordered)})
    return ordered
