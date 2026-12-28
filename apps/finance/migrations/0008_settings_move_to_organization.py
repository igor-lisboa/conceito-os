"""The business-day country moves from finance settings to the organization (Igor, 2026-12-28).

Each company's saved country becomes the one country in its list. The old table is then removed.
Backwards, the first country of each company is copied back, so the table can be rebuilt.
"""

from django.db import migrations


def copy_country_to_organization(apps, schema_editor):
    FinanceSettings = apps.get_model("finance", "FinanceSettings")
    Organization = apps.get_model("accounts", "Organization")
    for row in FinanceSettings.objects.exclude(business_day_country=""):
        Organization.objects.filter(pk=row.organization_id).update(
            business_day_countries=[row.business_day_country],
        )


def copy_country_back(apps, schema_editor):
    FinanceSettings = apps.get_model("finance", "FinanceSettings")
    Organization = apps.get_model("accounts", "Organization")
    for organization in Organization.objects.exclude(business_day_countries=[]):
        FinanceSettings.objects.update_or_create(
            organization_id=organization.pk,
            defaults={"business_day_country": organization.business_day_countries[0]},
        )


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0010_organization_finance_settings"),
        ("finance", "0007_finance_per_currency_repeat_days"),
    ]

    operations = [
        migrations.RunPython(copy_country_to_organization, copy_country_back),
        migrations.DeleteModel(
            name="FinanceSettings",
        ),
    ]
