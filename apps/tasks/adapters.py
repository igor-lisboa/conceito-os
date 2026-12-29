"""Django adapter for the task dates port used when a planned date changes (CAL-003).

A task follows the piece only when it was due on the old planned day, is still open,
and is linked to that piece. A task with its own deadline is left alone.
"""

from django.utils import timezone

from .models import Task


class DjangoTaskDates:
    def open_tasks(self, organization_id, content_id):
        return list(
            Task.objects.filter(
                organization_id=organization_id, content_id=content_id,
                done_at__isnull=True, canceled_at__isnull=True,
            ).values_list("client_id", "owner_id", "created_by_id")
        )

    def cancel_open_for_content(self, organization_id, content_id, *, details, when):
        """Cancel every open task of a deleted post; the reason keeps the post facts and the client name."""
        canceled = 0
        tasks = Task.objects.select_related("client").filter(
            organization_id=organization_id, content_id=content_id,
            done_at__isnull=True, canceled_at__isnull=True,
        )
        for task in tasks:
            facts = {**details, "client_name": task.client.name if task.client else ""}
            task.cancel(reason="post_deleted", details=facts)
            canceled += 1
        return canceled

    def follow_planned_date(self, organization_id, content_id, *, previous, current):
        old_day = timezone.localdate(previous)
        new_day = timezone.localdate(current)
        if old_day == new_day:
            return 0
        return Task.objects.filter(
            organization_id=organization_id,
            content_id=content_id,
            done_at__isnull=True, canceled_at__isnull=True,
            due_date=old_day,
        ).update(due_date=new_day)
