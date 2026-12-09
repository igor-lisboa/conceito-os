"""The client's contact email and approval rule (CLI-010, CLI-012, PRO-022).

Any one person, every person with access, or a set minimum. In minimum mode the number runs from
0 (approval not required) up to the number of people with access right now.
"""

from django.test import TestCase
from django.urls import reverse

from apps.clients import services
from apps.clients.models import Client
from apps.core.audit import AuditEvent
from apps.core.exceptions import DomainError
from apps.core.testing import add_client_contact, make_organization, make_owner


class ClientContactAndRuleTests(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.client_record = Client.objects.create(organization=self.agency, name="Padaria")
        add_client_contact(self.agency, self.client_record)
        add_client_contact(self.agency, self.client_record)
        self.client.force_login(self.owner.user)

    def save(self, **data):
        payload = {"name": "Padaria", "client_approval_required": "on", "approval_mode": "any"}
        payload.update(data)
        return self.client.post(reverse("client_edit", args=[self.client_record.pk]), payload)

    def test_contact_email_is_stored_in_lower_case(self):
        self.save(email="  Contato@Padaria.COM ")
        self.client_record.refresh_from_db()
        self.assertEqual(self.client_record.email, "contato@padaria.com")

    def test_an_invalid_contact_email_is_refused(self):
        response = self.save(email="not-an-email")
        self.assertEqual(response.status_code, 200)
        self.client_record.refresh_from_db()
        self.assertEqual(self.client_record.email, "")

    def test_the_rule_can_be_set_to_every_person_with_access(self):
        self.save(approval_mode="all")
        self.client_record.refresh_from_db()
        self.assertEqual(self.client_record.approval_mode, "all")

    def test_minimum_mode_stores_a_number_up_to_the_people_with_access(self):
        self.save(approval_mode="minimum", approval_minimum="2")
        self.client_record.refresh_from_db()
        self.assertEqual((self.client_record.approval_mode, self.client_record.approval_minimum), ("minimum", 2))
        self.assertTrue(self.client_record.client_approval_required)

    def test_zero_in_minimum_mode_means_approval_is_not_required(self):
        self.save(approval_mode="minimum", approval_minimum="0")
        self.client_record.refresh_from_db()
        self.assertEqual(self.client_record.approval_minimum, 0)
        self.assertFalse(self.client_record.client_approval_required)

    def test_minimum_mode_without_a_number_is_refused(self):
        response = self.save(approval_mode="minimum", approval_minimum="")
        self.assertEqual(response.status_code, 200)
        self.client_record.refresh_from_db()
        self.assertEqual(self.client_record.approval_mode, "any")

    def test_a_negative_number_is_refused(self):
        with self.assertRaisesMessage(DomainError, "The number cannot be negative."):
            services.update_client(
                self.owner,
                self.client_record,
                name="Padaria",
                client_approval_required=True,
                approval_mode="minimum",
                approval_minimum=-1,
            )

    def test_a_number_above_the_people_with_access_is_refused(self):
        with self.assertRaisesMessage(DomainError, "more than the people with access"):
            services.update_client(
                self.owner,
                self.client_record,
                name="Padaria",
                client_approval_required=True,
                approval_mode="minimum",
                approval_minimum=3,
            )

    def test_a_new_client_with_nobody_yet_can_only_be_not_required(self):
        with self.assertRaisesMessage(DomainError, "more than the people with access"):
            services.create_client(
                self.owner,
                name="Clínica",
                client_approval_required=True,
                approval_mode="minimum",
                approval_minimum=1,
            )

    def test_unknown_mode_is_refused(self):
        with self.assertRaisesMessage(DomainError, "Choose how many people must approve."):
            services.update_client(
                self.owner,
                self.client_record,
                name="Padaria",
                client_approval_required=True,
                approval_mode="majority",
            )

    def test_changing_the_rule_is_audited_with_old_and_new_values(self):
        self.save(approval_mode="all")

        event = AuditEvent.objects.filter(action="client.updated").latest("created_at")
        self.assertEqual(event.metadata["changes"]["approval_mode"], {"from": "any", "to": "all"})

    def test_removed_people_are_not_offered_as_approvers_and_are_not_listed(self):
        removed = add_client_contact(self.agency, self.client_record)
        removed.delete()

        response = self.client.get(reverse("client_detail", args=[self.client_record.pk]))

        self.assertEqual(len(response.context["contacts"]), 2)
        self.assertNotContains(response, removed.user.email)

    def test_contacts_are_listed_on_the_client_page(self):
        response = self.client.get(reverse("client_detail", args=[self.client_record.pk]))
        for membership in response.context["contacts"]:
            self.assertContains(response, membership.user.email)
