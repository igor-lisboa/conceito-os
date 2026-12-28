"""Soft delete and restore of tasks (D-137, answer 13A). Every change writes an audit event.

Who may delete: the people who can edit tasks (EDIT_CONTENT, the same as the task form).
Who may restore and see the Deleted page: owners and managers (APPROVE_INTERNAL, Claude's call, D-137).
"""

from django.utils import timezone

from apps.accounts.permissions import Capability, require_capability
from apps.core.audit import record_event
from apps.core.exceptions import NotFound

from .queries import deleted_tasks, visible_tasks


def delete_task(membership, task_pk):
    require_capability(membership, Capability.EDIT_CONTENT)
    task = visible_tasks(membership).filter(pk=task_pk).first()
    if task is None:
        raise NotFound("Task not found.")
    when = timezone.now()
    task.soft_delete(by_user_id=membership.user_id, when=when)
    _audit(membership, task, "task.deleted", when)
    return task


def restore_task(membership, task_pk):
    require_capability(membership, Capability.APPROVE_INTERNAL)
    task = deleted_tasks(membership).filter(pk=task_pk).first()
    if task is None:
        raise NotFound("Deleted task not found.")
    task.restore()
    _audit(membership, task, "task.restored", timezone.now())
    return task


def _audit(membership, task, action, when):
    record_event(
        organization=membership.organization,
        actor=membership.user,
        action=action,
        entity=task,
        metadata={"at": when.isoformat(), "client_id": str(task.client_id) if task.client_id else None},
    )
