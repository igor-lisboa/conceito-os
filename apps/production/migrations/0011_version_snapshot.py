# Each version keeps what the client saw: title, format and networks (PRO-051, PRO-052, DLV-033).

from django.db import migrations, models


def backfill(apps, schema_editor):
    """Existing versions get the piece's current title, format and networks. That is the best record
    available: versions before this change did not keep them (PROPOSAL, 2026-12-17)."""
    ContentVersion = apps.get_model("production", "ContentVersion")
    for version in ContentVersion.objects.select_related("content").prefetch_related("content__networks"):
        content = version.content
        version.title = content.title
        version.content_format = content.content_format
        version.networks = ",".join(sorted(network.network for network in content.networks.all()))
        version.save(update_fields=["title", "content_format", "networks"])


class Migration(migrations.Migration):

    dependencies = [
        ('production', '0010_post_networks_assignees'),
    ]

    operations = [
        migrations.AddField(
            model_name='contentversion',
            name='content_format',
            field=models.CharField(blank=True, max_length=20),
        ),
        migrations.AddField(
            model_name='contentversion',
            name='networks',
            field=models.CharField(blank=True, max_length=200),
        ),
        migrations.AddField(
            model_name='contentversion',
            name='title',
            field=models.CharField(blank=True, max_length=160),
        ),
        migrations.RunPython(backfill, migrations.RunPython.noop),
    ]
