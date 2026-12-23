"""Tasks and the people they are for: assignment, and reminders before the due date (NTF-007).

Only the responsible person is told, and only if they can see the task: a task linked to a client
is never announced to someone who cannot see that client (NTF-004).
"""

import datetime

from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import Membership
from apps.core.timezones import company_today
from apps.notifications.adapters import DjangoNotifier

from .models import Task
from .queries import visible_tasks

MAX_REMINDER_DAYS = 30  # the upper limit of the organization setting (PROPOSAL)


def _can_see(task, user):
    membership = Membership.objects.filter(user=user, organization_id=task.organization_id).first()
    return membership is not None and visible_tasks(membership).filter(pk=task.pk).exists()


def notify_task_assigned(task, actor):
    owner = task.owner
    if owner is None or owner.pk == actor.pk or not _can_see(task, owner):
        return []
    return DjangoNotifier().notify_users(
        users=[owner],
        kind="task_assigned",
        organization_id=task.organization_id,
        title=task.title,
        actor_user_id=actor.pk,
        event_key=f"task_assigned:{task.pk}:{owner.pk}",
        url=reverse("task_list") + "?mine=1",
    )


def send_due_reminders(today=None):
    """Tell each responsible person about open tasks due within their company's reminder days.

    One reminder per task and due date, so running it again the same day sends nothing new.
    Returns the number of reminders written.
    """
    # Each company counts "today" in its own time zone (G-40). The query window covers every zone.
    anchor = today or timezone.now().date()
    candidates = Task.objects.select_related("organization", "owner").filter(
        done_at__isnull=True, canceled_at__isnull=True,
        owner__isnull=False,
        due_date__gte=anchor - datetime.timedelta(days=1),
        due_date__lte=anchor + datetime.timedelta(days=MAX_REMINDER_DAYS + 1),
    )
    notifier = DjangoNotifier()
    written = 0
    for task in candidates:
        days = task.organization.task_reminder_days
        company_day = today or company_today(task.organization)
        if not 0 <= (task.due_date - company_day).days <= days or not _can_see(task, task.owner):
            continue
        created = notifier.notify_users(
            users=[task.owner],
            kind="task_due_soon",
            organization_id=task.organization_id,
            title=task.title,
            actor_user_id=None,
            event_key=f"task_due_soon:{task.pk}:{task.due_date.isoformat()}",
            url=reverse("task_list") + "?mine=1",
            extra={"due": task.due_date.strftime("%d/%m/%Y")},
        )
        written += len(created)
    return written
