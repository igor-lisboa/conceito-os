"""The Approval section of the client record (DLV-022).

Requirement IDs: CLI-018 (section, owner and account managers edit, lock and link days), CLI-010 (rule),
D-61 (approval without login), D-62 (link expiry, 30 days by default, 1 to 365).
"""

from django.test import TestCase
from django.urls import reverse

from apps.accounts.roles import Role
from apps.clients.models import Client, ClientAccess
from apps.core.models import AuditEvent
from apps.core.testing import make_membership, make_organization, make_owner


class ClientApprovalSectionTests(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.client_record = Client.objects.create(organization=self.agency, name="Padaria")
        self.client.force_login(self.owner.user)

    def save(self, **data):
        payload = {"name": "Padaria", "client_approval_required": "on", "approval_mode": "any"}
        payload.update(data)
        return self.client.post(reverse("client_edit", args=[self.client_record.pk]), payload)

    def test_the_without_login_switch_is_outside_the_who_must_approve_group(self):
        # Igor, 2026-12-28: checking "without login" hid the switch itself, because the group that hides
        # with "Who must approve" held it. The group holds only the rule and its number now.
        response = self.client.get(reverse("client_edit", args=[self.client_record.pk]))
        names = list(response.context["form"].fields)

        mode = names.index("approval_mode")
        self.assertEqual(names[mode + 1], "approval_minimum")
        for name in ("approval_without_login", "link_expires", "link_valid_days"):
            self.assertGreater(names.index(name), names.index("approval_minimum"))

    def test_the_link_expires_in_thirty_days_by_default(self):
        client = Client.objects.create(organization=self.agency, name="Nova")

        self.assertTrue(client.link_expires)
        self.assertEqual(client.link_valid_days, 30)
        self.assertFalse(client.approval_without_login)

    def test_without_login_fixes_the_rule_at_one_approval(self):
        self.save(approval_mode="all", approval_without_login="on")

        self.client_record.refresh_from_db()
        self.assertTrue(self.client_record.approval_without_login)
        self.assertEqual((self.client_record.approval_mode, self.client_record.approval_minimum), ("any", 1))

    def test_without_login_is_refused_when_approval_is_not_required(self):
        self.save(client_approval_required="", approval_without_login="on")

        self.client_record.refresh_from_db()
        self.assertFalse(self.client_record.approval_without_login)

    def test_the_link_days_must_be_between_1_and_365(self):
        for days in ("0", "366"):
            self.save(link_expires="on", link_valid_days=days)
            self.client_record.refresh_from_db()
            self.assertEqual(self.client_record.link_valid_days, 30, days)

    def test_a_valid_link_length_is_saved(self):
        self.save(link_expires="on", link_valid_days="365")

        self.client_record.refresh_from_db()
        self.assertEqual(self.client_record.link_valid_days, 365)
        self.assertTrue(self.client_record.link_expires)

    def test_the_link_can_be_set_not_to_expire(self):
        self.save(link_valid_days="10")  # link_expires unchecked: a box that posts nothing

        self.client_record.refresh_from_db()
        self.assertFalse(self.client_record.link_expires)

    def test_the_change_is_audited_with_the_old_and_new_values(self):
        self.save(approval_without_login="on")

        event = AuditEvent.objects.get(action="client.updated")
        self.assertEqual(event.metadata["changes"]["approval_without_login"], {"from": False, "to": True})

    def test_an_account_manager_with_access_can_edit_the_section(self):
        manager = make_membership(self.agency, Role.ACCOUNT_MANAGER)
        ClientAccess.objects.create(organization=self.agency, client=self.client_record, membership=manager)
        self.client.force_login(manager.user)

        self.save(link_expires="on", link_valid_days="7")

        self.client_record.refresh_from_db()
        self.assertEqual(self.client_record.link_valid_days, 7)

    def test_a_creative_cannot_edit_the_section(self):
        creative = make_membership(self.agency, Role.CREATIVE)
        self.client.force_login(creative.user)

        self.assertEqual(self.save(link_valid_days="7").status_code, 403)

    def test_the_form_shows_the_approval_section(self):
        response = self.client.get(reverse("client_edit", args=[self.client_record.pk]))

        self.assertContains(response, 'id="approval-section"')
        self.assertContains(response, "approval_without_login")
