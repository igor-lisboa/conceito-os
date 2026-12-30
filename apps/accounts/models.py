import uuid

from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from apps.core.choices import translated_choices
from apps.core.models import SoftDeleteModel, UUIDModel

from .fields import EncryptedSecretField
from .roles import Role

EMAIL_LANGUAGE_CHOICES = [
    ("en", "English"), ("pt-br", "Português (Brasil)"), ("pt-pt", "Português (Portugal)"), ("es", "Español"),
    ("fr", "Français"), ("it", "Italiano"), ("de", "Deutsch"),
]


class User(AbstractUser):
    """The login account. A person can belong to several organizations (see Membership).

    Email is required and unique: people sign in with it and reset their password through it.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    email = models.EmailField("email address", unique=True)
    # The language of the emails sent to this person (NTF-010). Blank = not chosen yet.
    language = models.CharField(max_length=10, blank=True, choices=EMAIL_LANGUAGE_CHOICES)
    # The person's own time zone (D-89, AUTH-045). Blank = use the company's time zone.
    timezone = models.CharField(max_length=60, blank=True, default="")

    REQUIRED_FIELDS = ["email"]

    def save(self, *args, **kwargs):
        # Store emails in lowercase. Uniqueness then means the same thing on every
        # database: some engines ignore case in unique checks, others do not.
        if self.email:
            self.email = self.email.lower()
        super().save(*args, **kwargs)


def default_currencies():
    return ["BRL"]


class Organization(UUIDModel):
    """A company using the platform (an agency). All business data belongs to one organization."""

    name = models.CharField(max_length=120)
    timezone = models.CharField(max_length=60, default="America/Sao_Paulo")
    # Finance settings of the company (Igor, 2026-12-28): the currencies it uses (at least one, several allowed)
    # and the countries whose holidays set its business days (none means weekdays only).
    currencies = models.JSONField(default=default_currencies)
    business_day_countries = models.JSONField(default=list, blank=True)
    # How many days before a task's due date its responsible person is reminded (NTF-007). PROPOSAL: 1 to 30 days.
    task_reminder_days = models.PositiveSmallIntegerField(
        default=3, validators=[MinValueValidator(1), MaxValueValidator(30)]
    )
    # Shown to the agency's clients in the portal, for a first contact only (POR-031). Empty: only the chat shows.
    contact_email = models.EmailField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


class Membership(SoftDeleteModel):
    """Links a user to an organization with one role inside it."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="memberships")
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="memberships")
    role = models.CharField(max_length=20, choices=translated_choices(Role))
    # D-16: a per-person permission. Only an owner can change it; it applies to account managers.
    crm_access = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    # Profile fields (D-76, D-86, AUTH-037, AUTH-038). Phone and birthday are optional.
    job_title = models.CharField(max_length=80, blank=True, default="")
    # Day and month only, no year (G-24): less personal data.
    birthday_day = models.PositiveSmallIntegerField(
        null=True, blank=True, validators=[MinValueValidator(1), MaxValueValidator(31)]
    )
    birthday_month = models.PositiveSmallIntegerField(
        null=True, blank=True, validators=[MinValueValidator(1), MaxValueValidator(12)]
    )
    phone = models.CharField(max_length=30, blank=True, default="")
    responsibilities = models.TextField(blank=True, default="")
    notes = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["created_at"]
        constraints = [
            models.UniqueConstraint(fields=["user", "organization"], name="unique_membership_per_org"),
        ]

    def __str__(self):
        return f"{self.user} @ {self.organization} ({Role(self.role).label})"


class MFADevice(UUIDModel):
    """An authenticator app linked to an account. Only a confirmed device is enforced at sign-in."""

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="mfa_device")
    # Encrypted at rest (TD-S11). The stored token is longer than the plain secret.
    secret = EncryptedSecretField(max_length=255)
    confirmed = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"MFA for {self.user}"


class LoginFailure(UUIDModel):
    """A count of failed sign-in attempts for one account or one network address (SEC-008).

    Stored in the database so every serverless instance sees the same count. Each failure
    is one atomic UPDATE (count = count + 1), so parallel attempts are all counted (TD-S9).
    """

    key = models.CharField(max_length=80, unique=True)
    count = models.PositiveIntegerField(default=0)
    # The window ends this long after the first failure; then the count starts again.
    expires_at = models.DateTimeField(db_index=True)

    def __str__(self):
        return f"{self.key}: {self.count}"
