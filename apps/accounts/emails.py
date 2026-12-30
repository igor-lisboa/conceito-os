"""Emails sent by the accounts app: the welcome message for new users.

Password recovery emails are sent by Django's built-in views (see accounts/urls.py).
"""

from django.conf import settings
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import translation

from apps.emails.services import send_email

# The team is Brazilian, so the welcome email is written in pt-BR when the person has not chosen a
# language yet (TD-S2, NTF-010). A new account has no choice yet, so it gets this default.
WELCOME_EMAIL_LANGUAGE = "pt-br"


def send_welcome_email(user):
    """Send the welcome message. A failure is recorded, not raised: a broken mail server
    must not break creating the account."""
    from .password_reset import only_company

    language = user.language or WELCOME_EMAIL_LANGUAGE
    with translation.override(language):
        context = {
            "user": user,
            "login_url": f"{settings.SITE_URL}{reverse('login')}",
        }
        subject = render_to_string("emails/welcome_subject.txt", context).strip()
        body = render_to_string("emails/welcome.txt", context)

    send_email(kind="welcome", to=user.email, recipient=user, organization=only_company(user), subject=subject,
               text=body, language=language)
