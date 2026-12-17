# Posts: several networks, one of nine formats, several assignees, internal card text and art reference
# (D-56 to D-59, G-06; PRO-046 to PRO-049).

import django.db.models.deletion
import uuid
from django.conf import settings
from django.db import migrations, models


# Frozen copy of the rules as they were on 2026-12-17. A migration must not follow later code changes.
OLD_CHANNEL_TO_NETWORK = {"instagram": "instagram", "tiktok": "tiktok"}
OLD_TIKTOK_VIDEO = "tiktok_video"
NEW_FORMAT_FOR_TIKTOK_VIDEO = "reels"  # G-06: TikTok video -> Reels, with the TikTok network
NETWORK_FOR_TIKTOK_VIDEO = "tiktok"


def forwards(apps, schema_editor):
    """Copy each piece's channel into its networks, its owner into its assignees (PRO-049).

    A piece with no owner gets the person who created its first version (PROPOSAL, 2026-12-17).
    A piece with neither is left with no assignee; the rule is checked when a new post is created.
    """
    ContentItem = apps.get_model("production", "ContentItem")
    ContentNetwork = apps.get_model("production", "ContentNetwork")
    ContentVersion = apps.get_model("production", "ContentVersion")

    # Static: the old code "feed" is renamed to the code the data model spec uses.
    ContentItem.objects.filter(content_format="feed").update(content_format="static")

    for item in ContentItem.objects.all().iterator():
        networks = {OLD_CHANNEL_TO_NETWORK.get(item.channel, item.channel)}
        if item.content_format == OLD_TIKTOK_VIDEO:
            networks.add(NETWORK_FOR_TIKTOK_VIDEO)
            item.content_format = NEW_FORMAT_FOR_TIKTOK_VIDEO
            item.save(update_fields=["content_format"])
        for network in sorted(networks):
            ContentNetwork.objects.create(organization_id=item.organization_id, content=item, network=network)

        assignee_id = item.owner_id
        if assignee_id is None:
            assignee_id = (
                ContentVersion.objects.filter(content=item, number=1).values_list("created_by_id", flat=True).first()
            )
        if assignee_id is not None:
            item.assignees.add(assignee_id)


def backwards(apps, schema_editor):
    """Best effort: the old schema has one channel and one owner. Networks the old schema did not have
    become Instagram, and TikTok is kept when the piece had it."""
    ContentItem = apps.get_model("production", "ContentItem")
    ContentItem.objects.filter(content_format="static").update(content_format="feed")
    ContentItem.objects.filter(content_format="trial_reels").update(content_format="reels")

    for item in ContentItem.objects.all().iterator():
        networks = set(item.networks.values_list("network", flat=True))
        item.channel = "tiktok" if "tiktok" in networks else "instagram"
        first_assignee = item.assignees.order_by("pk").values_list("pk", flat=True).first()
        item.owner_id = first_assignee
        item.save(update_fields=["channel", "owner"])


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0009_profile_and_time_zones'),
        ('production', '0009_board_columns'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name='ContentNetwork',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ('network', models.CharField(choices=[('instagram', 'Instagram'), ('facebook', 'Facebook'), ('tiktok', 'TikTok'), ('youtube', 'YouTube'), ('linkedin', 'LinkedIn')], max_length=20)),
                ('content', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='networks', to='production.contentitem')),
                ('organization', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='+', to='accounts.organization')),
            ],
            options={
                'ordering': ['network'],
                'constraints': [models.UniqueConstraint(fields=('content', 'network'), name='unique_network_per_content')],
            },
        ),
        migrations.AddField(
            model_name='contentitem',
            name='art_reference',
            field=models.CharField(blank=True, max_length=500),
        ),
        migrations.AddField(
            model_name='contentitem',
            name='assignees',
            field=models.ManyToManyField(blank=True, related_name='assigned_content', to=settings.AUTH_USER_MODEL),
        ),
        migrations.AddField(
            model_name='contentitem',
            name='card_text',
            field=models.TextField(blank=True),
        ),
        migrations.AlterField(
            model_name='contentitem',
            name='content_format',
            field=models.CharField(choices=[('static', 'Static'), ('carousel', 'Carousel'), ('reels', 'Reels'), ('trial_reels', 'Reels test'), ('shorts', 'Shorts'), ('lofi', 'Lo-fi'), ('story', 'Story'), ('script', 'Script'), ('article', 'Article')], max_length=20),
        ),
        migrations.RunPython(forwards, backwards),
        migrations.RemoveField(
            model_name='contentitem',
            name='channel',
        ),
        migrations.RemoveField(
            model_name='contentitem',
            name='owner',
        ),
    ]
