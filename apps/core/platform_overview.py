"""The platform administrator's overview of all companies (AUTH-031).

Counts and dates only: how many people, clients and content pieces each company has, and when
it was last active. No names, titles, captions or audit details leave this module, so the
overview does not open a company's private data (SEC-010).
"""

from apps.accounts.models import Membership
from apps.clients.models import Client
from apps.production.models import ContentItem

from .models import AuditEvent


def company_usage(organization):
    last = AuditEvent.objects.filter(organization=organization).order_by("-created_at").values_list(
        "created_at", flat=True
    ).first()
    return {
        "members": Membership.objects.filter(organization=organization).count(),
        "clients": Client.objects.filter(organization=organization, archived_at__isnull=True).count(),
        "content_pieces": ContentItem.objects.filter(organization=organization).count(),
        "last_activity": last,
    }
