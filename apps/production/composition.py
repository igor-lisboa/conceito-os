"""Composition root: the one place where ports are wired to Django adapters.

Views call build_content_service() and get a ready-to-use service. Nothing else
needs to know which database, clock, transaction or notifier is in use.
"""

from django.db import transaction
from django.utils import timezone

from apps.core.audit import DjangoAuditLog
from apps.notifications.adapters import DjangoNotifier
from apps.tasks.adapters import DjangoTaskDates

from .adapters.django_repository import DjangoContentRepository
from .application.content_service import ContentService


def build_content_service():
    return ContentService(
        repository=DjangoContentRepository(),
        audit=DjangoAuditLog(),
        clock=timezone.now,
        transaction=transaction.atomic,
        notifier=DjangoNotifier(),
        tasks=DjangoTaskDates(),
    )


def client_approval_policy(organization_id, client_id):
    """How this client approves (ARC-014). For the read side, which has no use case to call (ARC-015)."""
    return DjangoContentRepository().client_approval_policy(organization_id, client_id)
