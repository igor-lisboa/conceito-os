"""Run a job once a day, from whichever request arrives first that day (NTF-007, DLV-080).

Only one request can claim a day: the claim is a conditional UPDATE, so two requests at the same
moment cannot both run the job. A failure is logged and the job is not retried the same day.
"""

import logging

from django.utils import timezone

from .models import ScheduledRun

logger = logging.getLogger(__name__)


def run_once_per_day(name, action, day=None):
    """Run `action()` if nobody has run `name` today. Returns True when this call ran it."""
    today = day or timezone.localdate()
    ScheduledRun.objects.get_or_create(name=name)
    claimed = ScheduledRun.objects.filter(name=name).exclude(last_run_on=today).update(last_run_on=today)
    if not claimed:
        return False
    try:
        action()
    except Exception:
        logger.exception("Daily job %s failed on %s", name, today)
    return True
