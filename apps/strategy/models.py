"""Seasonal dates, research, strategy, identity and the 30-day plan of a client (DLV-207 to DLV-209).

The date catalogue itself is data, in seasonal_dates.py. Here are only the choices people make about it.
"""

from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _

from apps.core.models import SoftDeleteModel, UUIDModel


def _person():
    return models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                             related_name="+")


class ClientRecord(models.Model):
    """What every table of this app about a client has."""

    organization = models.ForeignKey("accounts.Organization", on_delete=models.CASCADE, related_name="+")
    client = models.ForeignKey("clients.Client", on_delete=models.CASCADE, related_name="+")

    class Meta:
        abstract = True


# --- seasonal dates (CAL-007 to CAL-009, CAL-046) --------------------------------------------------------------------


class SeasonalProfile(UUIDModel, ClientRecord):
    """The client's lines of business: what makes a date relevant to it (CAL-008)."""

    segments = models.JSONField(default=list, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["client"], name="uniq_seasonal_profile_client")]


class SeasonalLeadTime(UUIDModel):
    """How many days before a date each stage must be ready (CAL-009). One row per agency. 0 = no task."""

    # PROPOSAL (Claude's call): these numbers are a starting point; the agency changes them.
    organization = models.OneToOneField("accounts.Organization", on_delete=models.CASCADE, related_name="+")
    planning = models.PositiveSmallIntegerField(default=30)
    shooting = models.PositiveSmallIntegerField(default=20)
    design = models.PositiveSmallIntegerField(default=14)
    review = models.PositiveSmallIntegerField(default=10)
    approval = models.PositiveSmallIntegerField(default=7)


class AgencyDate(SoftDeleteModel):
    """A date the agency added, for one day of one year. The source is required, as in the catalogue (CAL-007)."""

    organization = models.ForeignKey("accounts.Organization", on_delete=models.CASCADE, related_name="+")
    name = models.CharField(max_length=120)
    day = models.DateField()
    segments = models.JSONField(default=list, blank=True)
    source = models.CharField(max_length=200)
    created_by = _person()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["day", "name"]


class SeasonalPick(UUIDModel, ClientRecord):
    """A date a person chose for a client. It keeps its own name, day and source: the catalogue may change later."""

    key = models.CharField(max_length=60)  # of the catalogue, or the id of the agency's own date
    name = models.CharField(max_length=120)
    day = models.DateField()
    source = models.CharField(max_length=200)
    picked_by = _person()
    tasks_created_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["day", "name"]
        constraints = [models.UniqueConstraint(fields=["client", "key", "day"], name="uniq_seasonal_pick")]

    @property
    def label(self):
        """The name in the reader's language when the date is in the catalogue; otherwise the name it was given."""
        from .seasonal_dates import NAMES

        return NAMES.get(self.key, self.name)

    @property
    def source_label(self):
        from .seasonal_dates import SOURCES

        return SOURCES.get(self.key, self.source)


# --- research (STR-001, STR-002, STR-006, STR-007) -------------------------------------------------------------------


class Competitor(SoftDeleteModel, ClientRecord):
    name = models.CharField(max_length=120)
    url = models.URLField(max_length=500, blank=True, default="")
    created_by = _person()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]


class ClaimKind(models.TextChoices):
    FACT = "fact", _("Fact")
    HYPOTHESIS = "hypothesis", _("Hypothesis")


class Topic(models.TextChoices):
    CHANNELS = "channels", _("Channels")
    BRAND = "brand", _("Brand")
    POSITIONING = "positioning", _("Positioning")
    AUDIENCE = "audience", _("Audience")
    OFFERS = "offers", _("Offers")
    COMPETITORS = "competitors", _("Competitors")


class ResearchClaim(SoftDeleteModel, ClientRecord):
    """One thing the team found or supposes. A fact always has a source and the date it was seen (STR-002)."""

    kind = models.CharField(max_length=12, choices=ClaimKind.choices)
    topic = models.CharField(max_length=12, choices=Topic.choices)
    competitor = models.ForeignKey(Competitor, null=True, blank=True, on_delete=models.SET_NULL, related_name="claims")
    text = models.CharField(max_length=1000)
    source = models.CharField(max_length=500, blank=True, default="")
    observed_on = models.DateField(null=True, blank=True)
    created_by = _person()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["topic", "-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=~models.Q(kind="fact") | (~models.Q(source="") & models.Q(observed_on__isnull=False)),
                name="fact_has_source_and_date",
            )
        ]


# --- strategy and identity: versions the client approves (STR-003, STR-004, BRD-001 to BRD-009) ----------------------


class VersionState(models.TextChoices):
    DRAFT = "draft", _("Draft")
    SENT = "sent", _("Sent to the client")
    APPROVED = "approved", _("Approved")
    RETURNED = "returned", _("Changes requested")


class ReviewedVersion(UUIDModel, ClientRecord):
    """One version. Only a draft can change; from the moment it is sent, its content is kept as it was (DAT-005)."""

    number = models.PositiveIntegerField()
    state = models.CharField(max_length=10, choices=VersionState.choices, default=VersionState.DRAFT)
    content = models.JSONField(default=dict, blank=True)
    revision = models.PositiveIntegerField(default=0)  # goes up at each save, so two people do not overwrite each other
    created_by = _person()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    # The internal approval: who let it go to the client, and when.
    sent_by = _person()
    sent_at = models.DateTimeField(null=True, blank=True)
    # The client's answer. When the team records it, `recorded_by` says who and `evidence` says how it was given.
    answered_by = _person()
    answered_name = models.CharField(max_length=160, blank=True, default="")
    answered_at = models.DateTimeField(null=True, blank=True)
    answer_comment = models.TextField(max_length=2000, blank=True, default="")
    recorded_by = _person()
    evidence = models.CharField(max_length=500, blank=True, default="")

    class Meta:
        abstract = True
        ordering = ["-number"]


class StrategyVersion(ReviewedVersion):
    class Meta(ReviewedVersion.Meta):
        constraints = [models.UniqueConstraint(fields=["client", "number"], name="uniq_strategy_version")]


class IdentityVersion(ReviewedVersion):
    # The visual direction the client chose, when there was more than one: its position in content["directions"].
    chosen_direction = models.PositiveSmallIntegerField(null=True, blank=True)

    class Meta(ReviewedVersion.Meta):
        constraints = [models.UniqueConstraint(fields=["client", "number"], name="uniq_identity_version")]


# --- the assisted 30-day plan (CAL-010, STR-005) ---------------------------------------------------------------------


class PlanState(models.TextChoices):
    DRAFT = "draft", _("Draft")
    APPROVED = "approved", _("Approved")
    DISCARDED = "discarded", _("Discarded")


class MonthPlan(UUIDModel, ClientRecord):
    """A suggestion of 30 days of posts. It creates nothing until a person reviews and approves it."""

    strategy = models.ForeignKey(StrategyVersion, on_delete=models.CASCADE, related_name="plans")
    state = models.CharField(max_length=10, choices=PlanState.choices, default=PlanState.DRAFT)
    starts_on = models.DateField()
    post_time = models.TimeField()
    posts_per_week = models.PositiveSmallIntegerField()
    network_formats = models.JSONField(default=dict)
    assignee = _person()
    rows = models.JSONField(default=list)  # [{"day", "title", "pillar", "seasonal", "keep"}]
    created_by = _person()
    created_at = models.DateTimeField(auto_now_add=True)
    approved_by = _person()
    approved_at = models.DateTimeField(null=True, blank=True)
    posts_created = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["-created_at"]
