"""Tells the owners that a client's payment is late (DLV-205; FIN-005, FIN-035, D-203).

Once per entry and due date, without the amount (FIN-007). Nothing is blocked and nothing goes to the client.
"""

from datetime import timedelta

from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import Membership
from apps.accounts.roles import Role
from apps.core.timezones import company_today
from apps.notifications.adapters import DjangoNotifier

from .models import CategoryType, EntryStatus, FinanceEntry

# The job runs every day. A week back covers days without a visit and never floods a company that starts using this.
DAYS_BACK = 7


def send_overdue_alerts(today=None):
    anchor = today or timezone.now().date()
    late = FinanceEntry.objects.select_related("organization", "client").filter(
        type=CategoryType.INCOME.value, status=EntryStatus.PENDING.value, client__isnull=False,
        due_date__range=(anchor - timedelta(days=DAYS_BACK), anchor),
    )
    written = 0
    for entry in late:
        if entry.due_date >= (today or company_today(entry.organization)):
            continue
        owners = Membership.objects.filter(organization=entry.organization, role=Role.OWNER.value)
        written += len(DjangoNotifier().notify_users(
            users=get_user_model().objects.filter(pk__in=owners.values("user_id")),
            kind="entry_overdue",
            organization_id=entry.organization_id,
            title=entry.description,
            actor_user_id=None,
            event_key=f"entry_overdue:{entry.pk}:{entry.due_date.isoformat()}",
            url=f"{reverse('finance_entries')}?month={entry.due_date:%Y-%m}&status=overdue",
            extra={"client": entry.client.name, "due": entry.due_date.strftime("%d/%m/%Y")},
        ))
    return written
