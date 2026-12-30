"""The only door to the AI: the monthly limit, the record of each request, and the failure rule (AI-003, ARC-007)."""

import datetime as dt
import logging

from django.conf import settings

from apps.core.exceptions import DomainError
from apps.core.timezones import company_today, company_zone

from .models import AiCall
from .providers import PROVIDERS

logger = logging.getLogger(__name__)


def provider():
    """The provider in use, or None when the AI is off (the default)."""
    chosen = PROVIDERS.get(settings.AI_PROVIDER)
    return chosen() if chosen else None


def calls_this_month(organization):
    first = company_today(organization).replace(day=1)
    month = dt.datetime.combine(first, dt.time.min, tzinfo=company_zone(organization))
    return AiCall.objects.filter(organization=organization, asked_at__gte=month).count()


def write(membership, task, facts):
    """Ask for one text. Every request is recorded, the ones that fail too. The facts are not recorded."""
    current = provider()
    if current is None:
        raise DomainError("The AI drafts are turned off.")
    if calls_this_month(membership.organization) >= settings.AI_MONTHLY_CALLS:
        raise DomainError("The company reached this month's limit of AI texts.")
    call = AiCall(organization=membership.organization, task=task, provider=current.name, asked_by=membership.user)
    try:
        answer = current.write(task, facts)
    except Exception as error:  # any provider can fail in its own way
        call.save()
        logger.exception("AI request failed (task=%s, provider=%s)", task, current.name)
        raise DomainError("The draft could not be written now. Nothing you wrote was lost. Try again.") from error
    call.units_in, call.units_out, call.cost, call.worked = answer.units_in, answer.units_out, answer.cost, True
    call.save()
    return answer.text
