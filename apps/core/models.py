import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone


class UUIDModel(models.Model):
    """Base for every table: the primary key is a GUID (UUID), not a counting number.

    Why: numbers in URLs (/content/12/) reveal how many records exist and let people
    guess neighbours. A GUID cannot be guessed, and it is the same on every database.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    class Meta:
        abstract = True


class SoftDeleteQuerySet(models.QuerySet):
    """Deleting marks rows as deleted; nothing is removed from the database (DAT-007)."""

    def delete(self):
        return self.update(deleted_at=timezone.now())


class SoftDeleteManager(models.Manager.from_queryset(SoftDeleteQuerySet)):
    """The default manager: deleted rows are invisible everywhere, by default."""

    def get_queryset(self):
        return super().get_queryset().filter(deleted_at__isnull=True)


class SoftDeleteModel(UUIDModel):
    """Base for records that are never removed. `objects` hides deleted rows;
    `all_objects` sees them (used for restore and for anonymization)."""

    deleted_at = models.DateTimeField(null=True, blank=True, editable=False)

    objects = SoftDeleteManager()
    all_objects = models.Manager.from_queryset(SoftDeleteQuerySet)()

    class Meta:
        abstract = True

    def delete(self, using=None, keep_parents=False):
        self.deleted_at = timezone.now()
        self.save(update_fields=["deleted_at"])


class AuditEventQuerySet(models.QuerySet):
    """Bulk writes skip model save/delete, so they are refused here too (SEC-007)."""

    def update(self, **kwargs):
        raise RuntimeError("Audit events are append-only and cannot be changed.")

    def delete(self):
        raise RuntimeError("Audit events are append-only and cannot be deleted.")


class AuditEvent(UUIDModel):
    """A record of something that happened. Rows are append-only: they can be
    created and read, but never edited or deleted (see save/delete below)."""

    # PROTECT, not CASCADE or SET_NULL: deleting an organization or a user would otherwise
    # remove or rewrite audit rows, and Django's cascade skips the guards above (SEC-007).
    organization = models.ForeignKey("accounts.Organization", on_delete=models.PROTECT, related_name="audit_events")
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.PROTECT, related_name="audit_events"
    )
    action = models.CharField(max_length=60)
    entity_type = models.CharField(max_length=60)
    entity_id = models.UUIDField()
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    objects = AuditEventQuerySet.as_manager()

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["organization", "entity_type", "entity_id"])]

    def __str__(self):
        return f"{self.action} on {self.entity_type}#{self.entity_id}"

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise RuntimeError("Audit events are append-only and cannot be changed.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise RuntimeError("Audit events are append-only and cannot be deleted.")


class ScheduledRun(UUIDModel):
    """The day a daily job last ran. Used to run a job once a day from the first request of that day (NTF-007).

    Why: the hosting has no scheduler yet (D-88, answer 8). Any page request may run the job; this row makes
    sure only one request per day does.
    """

    name = models.CharField(max_length=60, unique=True)
    last_run_on = models.DateField(null=True, blank=True)

    def __str__(self):
        return f"{self.name}: {self.last_run_on}"
