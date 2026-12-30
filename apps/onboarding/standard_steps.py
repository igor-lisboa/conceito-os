"""The agency's own standard steps (DLV-202; ONB-006, ONB-019; D-199).

The owner edits the list that new checklists start from. A checklist that already started is never changed: it is
the record of what was agreed for that client. Every change is audited with ids, never with the text.
"""

from django.db import transaction
from django.utils.translation import gettext

from apps.accounts.models import Organization
from apps.accounts.permissions import Capability, require_capability
from apps.core.audit import record_event
from apps.core.exceptions import DomainError, NotFound

from .models import ChecklistArea, ChecklistKind, StandardStep
from .standard_lists import DEFAULT_STEPS

LIST_CHANGED = "onboarding.standard_steps_changed"
TITLE_MAX_LENGTH = 200


def _has_own_list(organization, kind):
    # Deleted rows count: an owner who removed every step wants an empty list, not the D-81 one.
    return StandardStep.all_objects.filter(organization=organization, kind=kind).exists()


def titles_for_new_checklist(organization, kind):
    """(area, title) of each step a new checklist starts with, in order (ONB-013, ONB-019)."""
    kind = ChecklistKind(kind)
    if _has_own_list(organization, kind.value):
        rows = StandardStep.objects.filter(organization=organization, kind=kind.value)
        return [(row.area, row.title) for area in ChecklistArea for row in rows if row.area == area.value]
    return [(area.value, title) for area, titles in DEFAULT_STEPS[kind].items() for title in titles]


def _add_missing_standard(organization, kind):
    """Write the D-81 steps the list does not have, at the end. Returns how many were added."""
    rows = StandardStep.objects.filter(organization=organization, kind=kind.value)
    present = set(rows.values_list("standard_title", flat=True))
    position = max(rows.values_list("position", flat=True), default=0)
    missing = [
        (area, title) for area, titles in DEFAULT_STEPS[kind].items() for title in titles if title not in present
    ]
    StandardStep.objects.bulk_create(
        StandardStep(
            organization=organization, kind=kind.value, area=area.value, standard_title=title,
            position=position + number,
        )
        for number, (area, title) in enumerate(missing, start=1)
    )
    return len(missing)


@transaction.atomic
def areas_for_editing(membership, kind):
    """The list grouped by area. The first time, the D-81 steps become the agency's own rows."""
    require_capability(membership, Capability.EDIT_STANDARD_STEPS)
    kind = ChecklistKind(kind)
    # One request at a time, so two tabs opened together do not write the list twice.
    organization = Organization.objects.select_for_update().get(pk=membership.organization_id)
    if not _has_own_list(organization, kind.value):
        _add_missing_standard(organization, kind)
    rows = list(StandardStep.objects.filter(organization=organization, kind=kind.value))
    return [
        {
            "value": area.value,
            "label": gettext(area.label),
            "steps": [{"step": row, "label": label_of(row)} for row in rows if row.area == area.value],
        }
        for area in ChecklistArea
    ]


def label_of(row):
    return row.name or gettext(row.standard_title)


def _scoped(membership, step_pk):
    require_capability(membership, Capability.EDIT_STANDARD_STEPS)
    row = StandardStep.objects.filter(organization=membership.organization, pk=step_pk).first()
    if row is None:
        raise NotFound("Step not found.")
    return row


def _clean(title):
    title = (title or "").strip()
    if not title:
        raise DomainError("Enter a name for the step.")
    if len(title) > TITLE_MAX_LENGTH:
        raise DomainError("The name is too long.")
    return title


def _audit(membership, kind, change, step=None):
    record_event(
        organization=membership.organization,
        actor=membership.user,
        action=LIST_CHANGED,
        entity=step or membership.organization,
        metadata={"kind": kind, "change": change},
    )


@transaction.atomic
def add(membership, kind, area, title):
    require_capability(membership, Capability.EDIT_STANDARD_STEPS)
    if kind not in ChecklistKind.values() or area not in ChecklistArea.values():
        raise DomainError("Unknown area.")
    title = _clean(title)
    areas_for_editing(membership, kind)  # the list exists before the first own step
    rows = StandardStep.objects.filter(organization=membership.organization, kind=kind)
    row = StandardStep.objects.create(
        organization=membership.organization, kind=kind, area=area, name=title,
        position=max(rows.values_list("position", flat=True), default=0) + 1,
    )
    _audit(membership, kind, "added", row)
    return row


@transaction.atomic
def rename(membership, step_pk, title):
    row = _scoped(membership, step_pk)
    title = _clean(title)
    if title == label_of(row):
        return row  # nothing typed: a D-81 step keeps its translation
    row.name = title
    row.save(update_fields=["name"])
    _audit(membership, row.kind, "renamed", row)
    return row


@transaction.atomic
def move(membership, step_pk, *, up):
    """Swap with the neighbour inside the same area. At the edge nothing changes."""
    row = _scoped(membership, step_pk)
    same_area = list(StandardStep.objects.select_for_update().filter(
        organization=membership.organization, kind=row.kind, area=row.area,
    ))
    index = next(number for number, other in enumerate(same_area) if other.pk == row.pk)
    target = index - 1 if up else index + 1
    if not 0 <= target < len(same_area):
        return row
    other = same_area[target]
    row.position, other.position = other.position, row.position
    row.save(update_fields=["position"])
    other.save(update_fields=["position"])
    _audit(membership, row.kind, "moved", row)
    return row


@transaction.atomic
def remove(membership, step_pk):
    row = _scoped(membership, step_pk)
    row.delete()
    _audit(membership, row.kind, "removed", row)
    return row


@transaction.atomic
def restore(membership, kind):
    """Bring back the D-81 steps that were removed. The agency's own steps and new names stay."""
    require_capability(membership, Capability.EDIT_STANDARD_STEPS)
    areas_for_editing(membership, kind)
    if not _add_missing_standard(membership.organization, ChecklistKind(kind)):
        raise DomainError("No standard step is missing.")
    _audit(membership, kind, "restored")
