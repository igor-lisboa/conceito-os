"""The "forgot your password" email. Django makes the link; the email goes out like every other one (NTF-017)."""

from django.conf import settings
from django.contrib.auth.forms import PasswordResetForm
from django.contrib.auth.tokens import default_token_generator
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode
from django.utils.translation import get_language

from apps.core.exceptions import DomainError
from apps.emails.services import send_email

from .models import Membership


def reset_link(user):
    uid = urlsafe_base64_encode(force_bytes(user.pk))
    token = default_token_generator.make_token(user)
    return f"{settings.SITE_URL}{reverse('password_reset_confirm', args=[uid, token])}"


def link_to_send(email):
    """A new link for an email that is sent again (NTF-019)."""
    user = email.recipient
    if user is None or user.email != email.to or not user.is_active or not user.has_usable_password():
        raise DomainError("This account changed, so this email can no longer be sent.")
    return reset_link(user)


def only_company(user):
    """The person's company, when there is just one: with several, the email belongs to none in particular."""
    memberships = Membership.objects.select_related("organization").filter(user=user)[:2]
    return memberships[0].organization if len(memberships) == 1 else None


class RecordedPasswordResetForm(PasswordResetForm):
    def send_mail(self, subject_template_name, email_template_name, context, from_email, to_email,
                  html_email_template_name=None):
        user = context["user"]
        link = reset_link(user)
        send_email(
            kind="password_reset", to=to_email, recipient=user, organization=only_company(user),
            subject=render_to_string(subject_template_name, context),
            text=render_to_string(email_template_name, {**context, "link": link}),
            language=get_language(), secret="password_reset", link=link,
        )
