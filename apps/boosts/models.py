"""Paid boosts ledger (DLV-076; BST-001 to BST-004, BST-008, BST-011; D-79, D-83).

A typed ledger: nothing is read from or sent to an ad platform (BST-001). New results and cost per result are
computed, never stored (BST-004, BST-005). Deleted boosts are kept (DAT-007).
"""

from django.db import models

from apps.core.choices import translated_choices
from apps.core.currency import Currency
from apps.core.enums import LabeledEnum
from apps.core.models import SoftDeleteModel

from . import metrics


class BoostMetric(LabeledEnum):
    FOLLOWERS = ("followers", "Followers")
    MESSAGES = ("messages", "Messages")
    CLICKS = ("clicks", "Clicks")


class BoostStatus(LabeledEnum):
    ANALYSIS = ("analysis", "Analysis")
    ACTIVE = ("active", "Active")
    FINISHED = ("finished", "Finished")


class BoostPhase(LabeledEnum):
    VALIDATION = ("validation", "Validation")
    ANALYSIS = ("analysis", "Analysis")
    MOVEMENT = ("movement", "Movement")


class BoostResult(LabeledEnum):
    SCALE = ("scale", "Scale")
    POST_SWAP = ("post_swap", "Post swap")


class Boost(SoftDeleteModel):
    organization = models.ForeignKey("accounts.Organization", on_delete=models.CASCADE, related_name="+")
    client = models.ForeignKey("clients.Client", on_delete=models.PROTECT, related_name="boosts")
    date = models.DateField()
    theme = models.CharField(max_length=200, blank=True, default="")
    content_link = models.URLField(max_length=500, blank=True, default="")
    audience = models.CharField(max_length=200, blank=True, default="")
    metric = models.CharField(max_length=20, choices=translated_choices(BoostMetric))
    budget = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    budget_currency = models.CharField(
        max_length=3, choices=translated_choices(Currency), default=Currency.BRL.value
    )
    duration_days = models.PositiveIntegerField(null=True, blank=True)
    before = models.PositiveIntegerField(null=True, blank=True)
    after = models.PositiveIntegerField(null=True, blank=True)
    spent = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    spent_currency = models.CharField(
        max_length=3, choices=translated_choices(Currency), default=Currency.BRL.value
    )
    status = models.CharField(
        max_length=20, choices=translated_choices(BoostStatus), default=BoostStatus.ANALYSIS.value
    )
    phase = models.CharField(max_length=20, choices=translated_choices(BoostPhase), blank=True, default="")
    result = models.CharField(max_length=20, choices=translated_choices(BoostResult), blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "boosts"
        ordering = ["date", "id"]

    def __str__(self):
        return self.theme or str(self.pk)

    @property
    def new_results(self):
        return metrics.new_results(self.before, self.after)

    @property
    def cost_per_result(self):
        return metrics.cost_per_result(self.spent, self.new_results)
