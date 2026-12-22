"""Every permission change is audited with who, what, when and before/after (PRM-010)."""

from django.test import TestCase

from apps.accounts.roles import Role
from apps.accounts.team import set_crm_access, update_member
from apps.core.models import AuditEvent
from apps.core.testing import make_membership, make_organization, make_owner


# PRM-010: a role or CRM access change is audited with who, what, when and before/after.
class PermissionChangeAuditTests(TestCase):
    def setUp(self):
        self.agency = make_organization("Agência Auditoria")
        self.owner = make_owner(self.agency)
        self.ana = make_membership(self.agency, Role.CREATIVE, username="ana-auditoria")

    def test_a_role_change_is_audited_with_the_actor_and_before_and_after(self):
        update_member(self.owner, self.ana, role=Role.ACCOUNT_MANAGER.value)

        event = AuditEvent.objects.get(action="member.updated", entity_id=self.ana.pk)
        self.assertEqual(event.actor_id, self.owner.user_id)
        self.assertIsNotNone(event.created_at)
        self.assertEqual(event.metadata["role_from"], Role.CREATIVE.value)
        self.assertEqual(event.metadata["role_to"], Role.ACCOUNT_MANAGER.value)

    def test_a_crm_access_change_is_audited_with_before_and_after(self):
        set_crm_access(self.owner, self.ana, allowed=True)

        event = AuditEvent.objects.get(action="member.crm_access_changed", entity_id=self.ana.pk)
        self.assertEqual(event.actor_id, self.owner.user_id)
        self.assertIsNotNone(event.created_at)
        self.assertEqual(event.metadata, {"crm_access_from": False, "crm_access_to": True})

    def test_a_change_that_changes_nothing_is_not_audited(self):
        set_crm_access(self.owner, self.ana, allowed=False)

        self.assertFalse(AuditEvent.objects.filter(action="member.crm_access_changed").exists())
