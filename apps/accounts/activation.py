"""Account activation (D-80, G-26; AUTH-032 to AUTH-036).

Nobody sets a password for anyone. A new account has no password: the person gets a link,
valid for 7 days, and sets their own password there. The welcome email follows the activation.
The link is single-use: the stored password changes on activation, which changes the token.
"""

import hashlib

from django.conf import settings
from django.core import signing
from django.core.exceptions import ValidationError
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import translation
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode

from apps.core.exceptions import DomainError
from apps.emails.services import send_email

from .models import User

SALT = "apps.accounts.activation"
DEFAULT_TIMEOUT_SECONDS = 7 * 24 * 60 * 60  # 7 days (G-26)
INVITATION_LANGUAGE = "pt-br"


def timeout_seconds():
    return getattr(settings, "ACCOUNT_ACTIVATION_TIMEOUT_SECONDS", DEFAULT_TIMEOUT_SECONDS)


def _state_hash(user):
    # Depends on the stored password and the email: after activation the password changes, so an old link stops working.
    state = f"{user.pk}|{user.password}|{user.email}".encode()
    return hashlib.sha256(state).hexdigest()


def make_token(user):
    return signing.dumps({"h": _state_hash(user)}, salt=SALT, compress=True)


def is_waiting(user):
    """True until the person has set their password (AUTH-035). A new account has no usable password."""
    return not user.has_usable_password()


def user_for_link(uidb64, token):
    """Return the account the link is for, or None when the link is malformed, expired, used or altered."""
    try:
        user = User.objects.get(pk=urlsafe_base64_decode(uidb64).decode())
    except (User.DoesNotExist, ValidationError, ValueError, TypeError, UnicodeDecodeError):
        return None
    if not user.is_active or not is_waiting(user):
        return None
    try:
        payload = signing.loads(token, salt=SALT, max_age=timeout_seconds())
    except signing.BadSignature:  # also covers SignatureExpired
        return None
    if payload.get("h") != _state_hash(user):
        return None
    return user


def activation_link(user):
    uid = urlsafe_base64_encode(force_bytes(user.pk))
    return f"{settings.SITE_URL}{reverse('account_activate', args=[uid, make_token(user)])}"


def link_to_send(email):
    """A new link for an invitation that is sent again (NTF-019)."""
    user = email.recipient
    if user is None or user.email != email.to or not user.is_active or not is_waiting(user):
        raise DomainError("This person has already set a password, or the account changed. Nothing was sent.")
    return activation_link(user)


def send_activation_email(user, organization):
    """Email the link to set a password. Returns False when the send fails (D-125).

    The caller tells the owner and shows the link once, so the link is never written to the audit log, to a
    notification or to the stored copy of the email.
    """
    with translation.override(INVITATION_LANGUAGE):
        context = {"organization": organization.name, "link": activation_link(user)}
        subject = render_to_string("emails/invite_subject.txt", context).strip()
        body = render_to_string("emails/invite.txt", context)
    if settings.DEBUG:
        print(f"Activation link for {user.email}: {context['link']}")  # development only: the link is printed too
    return send_email(
        kind="activation", to=user.email, recipient=user, organization=organization, subject=subject, text=body,
        language=INVITATION_LANGUAGE, secret="activation", link=context["link"],
    )
