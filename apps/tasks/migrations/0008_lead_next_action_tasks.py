"""Each lead with a next-action text gets one task (D-131, answer 8B; CRM-018).

The task keeps the lead link, the text as its title, and the lead's next-action date as its expected date.
Owner (Claude's call, PROPOSAL): the lead's owner if there is one, else the first owner of the organization.
Leads without a date get a task with no date (listed under "Tasks without a date"). Anonymized leads are skipped.
The lead's own next-action fields are kept as they are.

Idempotent: a task with the same lead, title and date is not created again, including a deleted one.
Reversing does nothing: the tasks may have been edited since, so they are not removed automatically.
"""

from django.db import migrations

ROLE_OWNER = "owner"


def _owner_user_id(lead, memberships_by_id, first_owner_user_id):
    if lead.owner_id is not None:
        membership = memberships_by_id.get(lead.owner_id)
        if membership is not None:
            return membership.user_id
    return first_owner_user_id.get(lead.organization_id)


def lead_next_actions_to_tasks(apps, schema_editor):
    Lead = apps.get_model("crm", "Lead")
    Task = apps.get_model("tasks", "Task")
    Membership = apps.get_model("accounts", "Membership")

    # Historical models have no soft-delete manager, so the deleted memberships are filtered out here.
    memberships = list(Membership.objects.filter(deleted_at__isnull=True).order_by("id"))
    memberships_by_id = {membership.pk: membership for membership in memberships}
    first_owner_user_id = {}
    for membership in memberships:
        if membership.role == ROLE_OWNER:
            first_owner_user_id.setdefault(membership.organization_id, membership.user_id)

    leads = (
        Lead.objects.exclude(next_action="")
        .filter(anonymized_at__isnull=True)
        .order_by("created_at", "id")
    )
    for lead in leads:
        exists = Task.objects.filter(
            lead_id=lead.pk, title=lead.next_action, due_date=lead.next_action_date,
        ).exists()
        if exists:
            continue
        Task.objects.create(
            organization_id=lead.organization_id,
            lead_id=lead.pk,
            title=lead.next_action,
            due_date=lead.next_action_date,
            owner_id=_owner_user_id(lead, memberships_by_id, first_owner_user_id),
        )


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0009_profile_and_time_zones"),
        ("crm", "0005_lead_research_fields"),
        ("tasks", "0007_task_deleted_at_task_deleted_by"),
    ]

    operations = [
        migrations.RunPython(lead_next_actions_to_tasks, migrations.RunPython.noop),
    ]
