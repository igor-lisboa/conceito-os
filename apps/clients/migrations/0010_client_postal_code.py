"""The Brazilian CEP becomes a generic postal code (decision 9, 2026-12-23). Existing values are kept."""

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("clients", "0009_brand_xray"),
    ]

    operations = [
        migrations.RenameField(
            model_name="client",
            old_name="cep",
            new_name="postal_code",
        ),
        migrations.AlterField(
            model_name="client",
            name="postal_code",
            field=models.CharField(blank=True, default="", max_length=20),
        ),
    ]
