import logging

from django.contrib.auth.signals import user_login_failed
from django.db import transaction
from django.db.models.signals import post_save
from django.dispatch import receiver

from apps.core.http import client_address

from .emails import send_welcome_email
from .models import User

logger = logging.getLogger(__name__)


@receiver(post_save, sender=User)
def send_welcome_on_creation(sender, instance, created, raw=False, **kwargs):
    """Welcome a new user once their row is committed, so the email never points to a
    user that was rolled back. Invited users have no password yet: they get the
    invitation email instead (see accounts/team.py)."""
    if created and not raw and instance.email and instance.has_usable_password():
        transaction.on_commit(lambda: send_welcome_email(instance))


@receiver(user_login_failed)
def log_failed_sign_in(sender, credentials=None, request=None, **kwargs):
    """Log every failed sign-in (DLV-085, D-100): the time and the network address only.

    The username and the password are never logged.
    """
    address = client_address(request) if request is not None else ""
    logger.warning("Failed sign-in attempt from %s", address or "unknown address")
