"""The only way the platform sends an email: write it down, send it, write down what happened (NTF-017 to NTF-019)."""

import logging

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import translation
from django.utils.module_loading import import_string

from apps.accounts.admin_view import is_platform_admin
from apps.core.audit import record_event
from apps.core.exceptions import DomainError, Forbidden

from .models import Email, EmailAttempt, EmailOpen, EmailStatus

logger = logging.getLogger(__name__)

# Stands in the stored text where the email had a personal link (NTF-018). A link that opens an account is a secret.
SECRET_MARK = "https://hidden.invalid/personal-link"
# Each makes a new link for a person, or raises DomainError when the person no longer needs one.
SECRET_LINKS = {
    "activation": "apps.accounts.activation.link_to_send",
    "password_reset": "apps.accounts.password_reset.link_to_send",
}
EMAIL_VIEWED = "email.viewed"
EMAIL_RESENT = "email.resent"


def send_email(*, kind, to, subject, text, language, organization=None, recipient=None, secret="", link=""):
    """Send one email and keep it. Returns False when the mail server refused it; the reason is kept with the email.

    `secret` names the kind of personal link the text has, and `link` is that link: it is sent and not stored.
    """
    subject = " ".join(subject.split())
    if secret:
        text = text.replace(link, SECRET_MARK)
    with translation.override(language):
        html = render_to_string("emails/layout.html", {
            "subject": subject, "language": language, "site": settings.SITE_URL,
            "text": text.rsplit("\n-- ", 1)[0].strip(),  # the signature is part of the layout
        })
    email = Email.objects.create(
        organization=organization, recipient=recipient, kind=kind, to=to, subject=subject[:500], language=language,
        text=text, html=html, secret=secret,
    )
    return _try_to_send(email, link)


def resend(admin, email):
    """The administrator sends an email again: one that failed, or one that was already sent (NTF-019)."""
    if not is_platform_admin(admin):
        raise Forbidden
    if not email.text:
        raise DomainError("This person's data was removed, so the email cannot be sent again.")
    link = import_string(SECRET_LINKS[email.secret])(email) if email.secret else ""
    if email.organization:
        record_event(organization=email.organization, actor=admin, action=EMAIL_RESENT, entity=email)
    return _try_to_send(email, link, asked_by=admin)


def record_view(admin, email):
    """An email can hold a company's private data, so reading it leaves a trace in that company (SEC-010)."""
    if email.organization:
        record_event(organization=email.organization, actor=admin, action=EMAIL_VIEWED, entity=email)


def _try_to_send(email, link, asked_by=None):
    message = EmailMultiAlternatives(
        email.subject, _with_link(email.text, link), settings.DEFAULT_FROM_EMAIL, [email.to])
    message.attach_alternative(_with_image(_with_link(email.html, link), email), "text/html")
    error = ""
    try:
        message.send()
    except Exception as problem:  # any failure of the mail server is the administrator's to see, never the person's
        logger.exception("Could not send email %s (%s)", email.pk, email.kind)
        error = f"{type(problem).__name__}: {problem}"[:2000]
    EmailAttempt.objects.create(
        organization=email.organization, email=email, worked=not error, error=error, asked_by=asked_by)
    email.status = EmailStatus.FAILED if error else EmailStatus.SENT
    email.save(update_fields=["status"])
    return not error


def _with_link(body, link):
    return body.replace(SECRET_MARK, link) if link else body


def _with_image(html, email):
    """The invisible image is added to what is sent, never to what is stored: reading it here is not an opening."""
    address = f"{settings.SITE_URL}{reverse('email_image', args=[email.pk])}"
    return html.replace("</body>", f'<img src="{address}" width="1" height="1" alt="" style="border:0">\n</body>')


def forget_person(user, old_address):
    """Part of anonymizing a person: their emails keep only the kind, the date and the result (SEC-009)."""
    emails = Email.objects.filter(recipient=user) | Email.objects.filter(to__iexact=old_address)
    EmailOpen.objects.filter(email__in=emails.values("pk")).update(address="", device="", headers={})
    EmailAttempt.objects.filter(email__in=emails.values("pk")).update(error="")  # a server can repeat the address
    emails.update(to=user.email, subject="", text="", html="")
