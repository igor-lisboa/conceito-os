from datetime import timedelta

from django.db import migrations
from django.db.models import Max


def fill_fee_series(apps, schema_editor):
    """Client fees from before D-197: filled up to the month of their last entry; some were stopped by hand."""
    series_model = apps.get_model("finance", "RecurringSeries")
    entry_model = apps.get_model("finance", "FinanceEntry")
    events = apps.get_model("core", "AuditEvent").objects

    def last_event(series, action):
        return events.filter(action=action, entity_id=series.pk).aggregate(last=Max("created_at"))["last"]

    for series in series_model.objects.filter(kind="client_fee"):
        last = entry_model._base_manager.filter(series=series).aggregate(last=Max("due_date"))["last"]
        month_start = (last or series.starts_on).replace(day=1)
        next_month = (month_start + timedelta(days=32)).replace(day=1)
        series.filled_until = next_month - timedelta(days=1)
        stopped, saved = last_event(series, "finance.series_stopped"), last_event(series, "finance.fee_changed")
        series.stopped = stopped is not None and (saved is None or saved < stopped)  # saving the fee starts it again
        series.save(update_fields=["filled_until", "stopped"])


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0003_scheduled_run"),
        ("finance", "0011_series_filled_until"),
    ]

    operations = [migrations.RunPython(fill_fee_series, migrations.RunPython.noop)]
