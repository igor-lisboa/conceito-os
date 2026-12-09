from django.db import migrations, models
from django.utils import timezone


def backfill_anonymized_at(apps, schema_editor):
    # Leads anonymized before this field existed carry the marker name; record the time now.
    Lead = apps.get_model("crm", "Lead")
    Lead.objects.filter(name="Anonymized lead", anonymized_at__isnull=True).update(anonymized_at=timezone.now())


class Migration(migrations.Migration):

    dependencies = [
        ("crm", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="lead",
            name="anonymized_at",
            field=models.DateTimeField(blank=True, editable=False, null=True),
        ),
        migrations.RunPython(backfill_anonymized_at, migrations.RunPython.noop),
    ]
