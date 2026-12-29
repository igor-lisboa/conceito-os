"""FIN-016, FIN-017: the month each client fee entry is for, and whether the owner edited the entry by hand.

Entries that already exist take the month of their due date. Edits made before this migration are not marked: the
table did not record them.
"""

from django.db import migrations, models


def fill_fee_month(apps, schema_editor):
    entry_model = apps.get_model("finance", "FinanceEntry")
    entries = entry_model.objects.filter(series__kind="client_fee", deleted_at__isnull=True)
    for entry in entries.only("id", "due_date").iterator():
        entry_model.objects.filter(pk=entry.pk).update(fee_month=entry.due_date.replace(day=1))


class Migration(migrations.Migration):

    dependencies = [
        ("finance", "0008_settings_move_to_organization"),
    ]

    operations = [
        migrations.AddField(
            model_name="financeentry",
            name="edited_by_hand",
            field=models.BooleanField(default=False, editable=False),
        ),
        migrations.AddField(
            model_name="financeentry",
            name="fee_month",
            field=models.DateField(blank=True, editable=False, null=True),
        ),
        migrations.RunPython(fill_fee_month, migrations.RunPython.noop),
    ]
