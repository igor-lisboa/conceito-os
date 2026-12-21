"""Onboarding and offboarding rules (DLV-062; ONB-011 to ONB-017; G-23).

The rules live here, not in the page:
- a person sees a client's checklist only when the client is visible to them (SEC-017, NotFound otherwise);
- only the owner, and the account managers who have the client, tick steps, add steps and write notes
  (ONB-017, Forbidden otherwise); offboarding is started by the owner only (ONB-017);
- every tick, untick, note change, add, delete, hide and show is written to the audit trail (ONB-014, ONB-015).
  Audit entries carry ids, never the text of a note or of a step title.
"""

from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext, gettext_noop

from apps.accounts.roles import Role
from apps.clients.models import ClientAccess
from apps.clients.queries import visible_clients
from apps.core.audit import record_event
from apps.core.exceptions import DomainError, Forbidden, NotFound

from .models import Checklist, ChecklistArea, ChecklistKind, ChecklistStep

CHECKLIST_STARTED = "onboarding.started"
STEP_ADDED = "onboarding.step_added"
STEP_DELETED = "onboarding.step_deleted"
STEP_TICKED = "onboarding.step_ticked"
STEP_UNTICKED = "onboarding.step_unticked"
NOTE_CHANGED = "onboarding.note_changed"
STEP_HIDDEN = "onboarding.step_hidden"
STEP_SHOWN = "onboarding.step_shown"

NOTE_MAX_LENGTH = 1000
TITLE_MAX_LENGTH = 200

# The standard lists (ONB-013, D-81). Titles are English identifiers, translated when shown.
DEFAULT_STEPS = {
    ChecklistKind.ONBOARDING: {
        ChecklistArea.ADMINISTRATIVE: [
            gettext_noop("Contract signed"),
            gettext_noop("Briefing received"),
            gettext_noop("Client registered"),
        ],
        ChecklistArea.FINANCIAL: [
            gettext_noop("Invoice (NF) data collected"),
            gettext_noop("Fee entered in finance"),
            gettext_noop("First payment set up"),
        ],
        ChecklistArea.CLIENT_SERVICE: [
            gettext_noop("Kickoff meeting"),
            gettext_noop("WhatsApp group created"),
            gettext_noop("Social network access requested"),
            gettext_noop("Meta Business Suite access requested"),
        ],
        ChecklistArea.OPERATIONAL: [
            gettext_noop("First content plan created"),
            gettext_noop("Visual identity mapped"),
            gettext_noop("Accesses granted"),
        ],
    },
    ChecklistKind.OFFBOARDING: {
        ChecklistArea.ADMINISTRATIVE: [
            gettext_noop("Termination signed"),
            gettext_noop("End date set"),
        ],
        ChecklistArea.FINANCIAL: [
            gettext_noop("Financial items settled"),
            gettext_noop("Last invoice issued"),
        ],
        ChecklistArea.CLIENT_SERVICE: [
            gettext_noop("Closing meeting held"),
            gettext_noop("Final feedback collected"),
        ],
        ChecklistArea.OPERATIONAL: [
            gettext_noop("Social network access returned or removed"),
            gettext_noop("Files delivered to the client"),
            gettext_noop("Accesses removed"),
        ],
    },
}


# --- who may do what -------------------------------------------------------------------------------------------


def can_manage(membership, client):
    """The owner, or an account manager who has this client (ONB-017)."""
    if membership.role == Role.OWNER:
        return True
    if membership.role == Role.ACCOUNT_MANAGER:
        return ClientAccess.objects.filter(client=client, membership=membership).exists()
    return False


def _require_manager(membership, client):
    if not can_manage(membership, client):
        raise Forbidden("No permission: manage_checklist")


def visible_client(membership, client_pk):
    client = visible_clients(membership).filter(pk=client_pk).first()
    if client is None:
        raise NotFound("Client not found.")
    return client


def scoped_checklist(membership, checklist_pk):
    checklist = (
        Checklist.objects.select_related("client")
        .filter(organization=membership.organization, pk=checklist_pk)
        .first()
    )
    if checklist is None or not visible_clients(membership).filter(pk=checklist.client_id).exists():
        raise NotFound("Checklist not found.")
    return checklist


def scoped_step(membership, step_pk):
    step = (
        ChecklistStep.objects.select_related("checklist__client")
        .filter(organization=membership.organization, pk=step_pk)
        .first()
    )
    if step is None or not visible_clients(membership).filter(pk=step.checklist.client_id).exists():
        raise NotFound("Step not found.")
    return step


def checklist_for(membership, client, kind):
    """The client's checklist of this kind, or None when it has not started. Scope is checked here."""
    visible_client(membership, client.pk)
    return Checklist.objects.filter(organization=membership.organization, client=client, kind=kind).first()


# --- starting ------------------------------------------------------------------------------------------------


def _create_checklist(organization, client, kind, by_user):
    checklist = Checklist.objects.create(
        organization=organization, client=client, kind=kind, started_by=by_user
    )
    position = 0
    for area, titles in DEFAULT_STEPS[kind].items():
        for title in titles:
            position += 1
            ChecklistStep.objects.create(
                organization=organization,
                checklist=checklist,
                area=area.value,
                title=title,
                is_default=True,
                position=position,
            )
    record_event(
        organization=organization,
        actor=by_user,
        action=CHECKLIST_STARTED,
        entity=checklist,
        metadata={"client": str(client.pk), "kind": kind.value},
    )
    return checklist


@transaction.atomic
def start_onboarding_for_new_client(membership, client):
    """Called when a client is created (ONB-017, CLI-006). The creation itself was already authorized."""
    return _create_checklist(membership.organization, client, ChecklistKind.ONBOARDING, membership.user)


@transaction.atomic
def start_checklist(membership, client, kind):
    """Start a checklist for a client that does not have one yet. Offboarding is the owner's choice (ONB-017)."""
    client = visible_client(membership, client.pk)
    if kind == ChecklistKind.OFFBOARDING.value:
        if membership.role != Role.OWNER:
            raise Forbidden("No permission: start_offboarding")
    else:
        _require_manager(membership, client)
    if Checklist.objects.filter(organization=membership.organization, client=client, kind=kind).exists():
        raise DomainError("This checklist has already started.")
    return _create_checklist(membership.organization, client, ChecklistKind(kind), membership.user)


# --- steps ---------------------------------------------------------------------------------------------------


def progress(steps):
    """Done, total and percent for the steps given. Hidden steps are not passed in (ONB-014, ONB-016).

    The percent is None (shown as N/D) when there are no steps to count. It is rounded down.
    """
    active = [step for step in steps if step.hidden_at is None]
    done = sum(1 for step in active if step.done_at is not None)
    total = len(active)
    percent = None if total == 0 else done * 100 // total
    return {"done": done, "total": total, "percent": percent}


@transaction.atomic
def tick_step(membership, step_pk, *, done):
    """Tick or untick one step (ONB-015). Records who and when; an unchanged step is not audited again."""
    step = scoped_step(membership, step_pk)
    _require_manager(membership, step.checklist.client)
    if step.hidden_at is not None:
        raise DomainError("Show the step before changing it.")
    if done == (step.done_at is not None):
        return step

    if done:
        step.done_at = timezone.now()
        step.done_by = membership.user
    else:
        step.done_at = None
        step.done_by = None
    step.save(update_fields=["done_at", "done_by"])
    record_event(
        organization=membership.organization,
        actor=membership.user,
        action=STEP_TICKED if done else STEP_UNTICKED,
        entity=step,
        metadata={"checklist": str(step.checklist_id), "client": str(step.checklist.client_id)},
    )
    return step


@transaction.atomic
def save_note(membership, step_pk, note):
    """Write the note of one step (ONB-015). Only a real change is audited; the text is not put in the log."""
    step = scoped_step(membership, step_pk)
    _require_manager(membership, step.checklist.client)
    note = (note or "").strip()
    if len(note) > NOTE_MAX_LENGTH:
        raise DomainError("The note is too long.")
    if note == step.note:
        return step

    step.note = note
    step.save(update_fields=["note"])
    record_event(
        organization=membership.organization,
        actor=membership.user,
        action=NOTE_CHANGED,
        entity=step,
        metadata={"checklist": str(step.checklist_id), "client": str(step.checklist.client_id)},
    )
    return step


@transaction.atomic
def add_step(membership, checklist_pk, area, title):
    """Add a custom step to one client's checklist, in any area (ONB-014). It does not touch other clients."""
    checklist = scoped_checklist(membership, checklist_pk)
    _require_manager(membership, checklist.client)
    title = (title or "").strip()
    if not title:
        raise DomainError("Enter a name for the step.")
    if len(title) > TITLE_MAX_LENGTH:
        raise DomainError("The name is too long.")
    if area not in ChecklistArea.values():
        raise DomainError("Unknown area.")

    last = checklist.steps.order_by("-position").values_list("position", flat=True).first() or 0
    step = ChecklistStep.objects.create(
        organization=membership.organization,
        checklist=checklist,
        area=area,
        title=title,
        is_default=False,
        position=last + 1,
    )
    record_event(
        organization=membership.organization,
        actor=membership.user,
        action=STEP_ADDED,
        entity=step,
        metadata={"checklist": str(checklist.pk), "client": str(checklist.client_id)},
    )
    return step


@transaction.atomic
def delete_step(membership, step_pk):
    """Delete a custom step (ONB-014). A default step is hidden instead, never deleted (D-82)."""
    step = scoped_step(membership, step_pk)
    _require_manager(membership, step.checklist.client)
    if step.is_default:
        raise DomainError("A default step is hidden, not deleted.")
    record_event(
        organization=membership.organization,
        actor=membership.user,
        action=STEP_DELETED,
        entity=step,
        metadata={"checklist": str(step.checklist_id), "client": str(step.checklist.client_id)},
    )
    step.delete()
    return step


@transaction.atomic
def set_hidden(membership, step_pk, *, hidden):
    """Hide or show a default step on one client (ONB-014, D-82). Both directions are audited."""
    step = scoped_step(membership, step_pk)
    _require_manager(membership, step.checklist.client)
    if not step.is_default:
        raise DomainError("Only default steps can be hidden.")
    if hidden == (step.hidden_at is not None):
        return step

    if hidden:
        step.hidden_at = timezone.now()
        step.hidden_by = membership.user
    else:
        step.hidden_at = None
        step.hidden_by = None
    step.save(update_fields=["hidden_at", "hidden_by"])
    record_event(
        organization=membership.organization,
        actor=membership.user,
        action=STEP_HIDDEN if hidden else STEP_SHOWN,
        entity=step,
        metadata={"checklist": str(step.checklist_id), "client": str(step.checklist.client_id)},
    )
    return step


# --- reading -------------------------------------------------------------------------------------------------


def checklist_view(checklist, *, show_hidden=False):
    """The checklist grouped by area, with a counter per area and the overall progress (ONB-012, ONB-016).

    Labels are translated here: a default step's title is an English identifier (ONB-013).
    """
    steps = list(checklist.steps.all())
    areas = []
    for area in ChecklistArea:
        area_steps = [step for step in steps if step.area == area.value]
        visible = area_steps if show_hidden else [step for step in area_steps if step.hidden_at is None]
        areas.append({
            "value": area.value,
            "label": gettext(area.label),
            "steps": [{"step": step, "label": gettext(step.title) if step.is_default else step.title}
                      for step in visible],
            "counter": progress(area_steps),
        })
    return {"areas": areas, "overall": progress(steps), "hidden_count": sum(1 for s in steps if s.hidden_at)}
