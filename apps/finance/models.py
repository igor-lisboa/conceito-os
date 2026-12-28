"""The agency's own money: finance categories (DLV-070; FIN-019, D-70, G-18).

Context A only (agency finance). SaaS billing (context B) is a separate module (FIN, BIL).
"""

from django.db import models

from apps.core.choices import translated_choices
from apps.core.currency import Currency
from apps.core.enums import LabeledEnum
from apps.core.models import SoftDeleteModel, UUIDModel


class CategoryType(LabeledEnum):
    INCOME = ("income", "Income")
    EXPENSE = ("expense", "Expense")


class FinanceCategory(UUIDModel):
    """A category of one type. A category in use is archived, never deleted (FIN-019)."""

    organization = models.ForeignKey("accounts.Organization", on_delete=models.CASCADE, related_name="+")
    type = models.CharField(max_length=10, choices=translated_choices(CategoryType))
    name = models.CharField(max_length=80)
    archived_at = models.DateTimeField(null=True, blank=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "finance_categories"
        ordering = ["type", "name"]

    def __str__(self):
        return self.name

    @property
    def is_archived(self):
        return self.archived_at is not None


class EntryStatus(LabeledEnum):
    PENDING = ("pending", "Pending")
    PAID = ("paid", "Paid")


class RecurringFrequency(LabeledEnum):
    WEEKLY = ("weekly", "Weekly")
    MONTHLY = ("monthly", "Monthly")
    QUARTERLY = ("quarterly", "Quarterly")
    YEARLY = ("yearly", "Yearly")


class SeriesKind(LabeledEnum):
    MANUAL = ("manual", "Manual")
    CLIENT_FEE = ("client_fee", "Client fee")


class RecurringSeries(UUIDModel):
    """The series of a repeating entry: how often and on which day (D-68, FIN-014). Entries link to it.

    A client fee series (CLI-019, FIN-016) has kind CLIENT_FEE and one client; its entries follow the fee.
    """

    organization = models.ForeignKey("accounts.Organization", on_delete=models.CASCADE, related_name="+")
    kind = models.CharField(max_length=12, choices=translated_choices(SeriesKind), default=SeriesKind.MANUAL.value)
    client = models.ForeignKey(
        "clients.Client", null=True, blank=True, on_delete=models.SET_NULL, related_name="fee_series"
    )
    frequency = models.CharField(max_length=10, choices=translated_choices(RecurringFrequency))
    # Exactly one day rule is set (D-156, CAL-043): weekday (weekly), business_day (monthly) or day_of_month.
    day_of_month = models.PositiveSmallIntegerField(null=True, blank=True)
    business_day = models.PositiveSmallIntegerField(null=True, blank=True)
    weekday = models.PositiveSmallIntegerField(null=True, blank=True, help_text="0 = Monday ... 6 = Sunday.")
    starts_on = models.DateField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "recurring_series"


class FinanceEntry(SoftDeleteModel):
    """One income or expense of the agency (FIN-011). Deleted entries are kept, not removed (DAT-007).

    "Overdue" is not stored: it is computed from the status and the due date (FIN-013, DAT-019).
    """

    organization = models.ForeignKey("accounts.Organization", on_delete=models.CASCADE, related_name="+")
    description = models.CharField(max_length=200)
    type = models.CharField(max_length=10, choices=translated_choices(CategoryType))
    category = models.ForeignKey(FinanceCategory, on_delete=models.PROTECT, related_name="entries")
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    # D-130, UXC-24: the amount keeps its own currency. Reais are the default; there is no conversion.
    currency = models.CharField(max_length=3, choices=translated_choices(Currency), default=Currency.BRL.value)
    due_date = models.DateField()
    status = models.CharField(max_length=10, choices=translated_choices(EntryStatus), default=EntryStatus.PENDING.value)
    paid_at = models.DateTimeField(null=True, blank=True)
    client = models.ForeignKey(
        "clients.Client", null=True, blank=True, on_delete=models.SET_NULL, related_name="finance_entries"
    )
    notes = models.TextField(blank=True)
    series = models.ForeignKey(
        RecurringSeries, null=True, blank=True, on_delete=models.SET_NULL, related_name="entries"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "finance_entries"
        ordering = ["due_date", "description"]
        verbose_name_plural = "finance entries"

    def __str__(self):
        return self.description


class MonthOpeningBalance(UUIDModel):
    """The opening balance typed for one month and one currency (FIN-020, D-71, D-158). Months without one carry
    the previous closing of the same currency.

    A negative amount is a negative balance. Every change is audited (FIN-021). No conversion between currencies.
    """

    organization = models.ForeignKey("accounts.Organization", on_delete=models.CASCADE, related_name="+")
    year = models.PositiveSmallIntegerField()
    month = models.PositiveSmallIntegerField()
    currency = models.CharField(max_length=3, choices=translated_choices(Currency), default=Currency.BRL.value)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "finance_month_opening_balances"
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "year", "month", "currency"], name="uniq_finance_opening_month_currency",
            ),
        ]


class FinanceSettings(UUIDModel):
    """Finance settings of one organization (D-156, CAL-043). Blank country: no business-day repeat is allowed.

    The country names the holiday calendar used for business days (apps/holidays). It is not hard-coded anywhere.
    """

    organization = models.OneToOneField("accounts.Organization", on_delete=models.CASCADE, related_name="+")
    business_day_country = models.CharField(max_length=2, blank=True, default="")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "finance_settings"
