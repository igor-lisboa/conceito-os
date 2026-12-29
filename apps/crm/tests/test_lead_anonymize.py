"""A lead's personal data can be anonymized; the pipeline record stays (DAT-011, D-17)."""

from django.test import TestCase
from django.urls import reverse

from apps.accounts.roles import Role
from apps.core.audit import AuditEvent
from apps.core.testing import make_membership, make_organization, make_owner
from apps.crm.anonymize import ANONYMIZED_NAME, LEAD_ANONYMIZED, anonymize_lead
from apps.crm.models import Lead, Proposal
from apps.tasks.models import Task


class LeadAnonymizeTests(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.lead = Lead.objects.create(
            organization=self.agency, name="Ana Souza", contact="ana@example.com",
            notes="Quer fazer 3 posts", next_action="Ligar", stage="warm",
        )

    def test_the_personal_fields_are_replaced_and_the_stage_stays(self):
        """CRM-013: anonymizing replaces the personal fields and keeps the stage."""
        anonymize_lead(self.owner, self.lead)

        self.lead.refresh_from_db()
        self.assertEqual(self.lead.name, ANONYMIZED_NAME)
        self.assertEqual(self.lead.contact, "")
        self.assertEqual(self.lead.notes, "")
        self.assertEqual(self.lead.next_action, "")
        self.assertEqual(self.lead.stage, "warm")

    def test_the_text_of_its_tasks_and_proposals_goes_too(self):
        """CRM-013, CRM-018: the next action lives on as a task, so the task must not keep the person's data."""
        task = Task.objects.create(
            organization=self.agency, lead=self.lead, title="Ligar para Ana Souza", notes="11 98765-4321",
        )
        other = Task.objects.create(organization=self.agency, title="Outra tarefa", notes="Fica")
        proposal = Proposal.objects.create(
            organization=self.agency, lead=self.lead, title="Plano para ANA SOUZA", amount=100,
        )

        anonymize_lead(self.owner, self.lead)

        task.refresh_from_db()
        other.refresh_from_db()
        proposal.refresh_from_db()
        self.assertEqual((task.title, task.notes), (ANONYMIZED_NAME, ""))
        self.assertEqual((other.title, other.notes), ("Outra tarefa", "Fica"))
        self.assertEqual(proposal.title, f"Plano para {ANONYMIZED_NAME}")

    def test_it_is_audited_without_the_personal_data(self):
        anonymize_lead(self.owner, self.lead)

        event = AuditEvent.objects.get(action=LEAD_ANONYMIZED)
        self.assertNotIn("Ana Souza", str(event.metadata))
        self.assertNotIn("ana@example.com", str(event.metadata))

    def test_anonymizing_twice_does_nothing_new(self):
        anonymize_lead(self.owner, self.lead)
        anonymize_lead(self.owner, self.lead)
        self.assertEqual(AuditEvent.objects.filter(action=LEAD_ANONYMIZED).count(), 1)

    def test_a_manager_without_crm_access_cannot_anonymize(self):
        manager = make_membership(self.agency, Role.ACCOUNT_MANAGER, username="ana")
        self.client.force_login(manager.user)

        self.client.post(reverse("lead_anonymize", args=[self.lead.pk]))

        self.lead.refresh_from_db()
        self.assertEqual(self.lead.name, "Ana Souza")

    def test_the_owner_anonymizes_from_the_board(self):
        self.client.force_login(self.owner.user)
        self.client.post(reverse("lead_anonymize", args=[self.lead.pk]))
        self.lead.refresh_from_db()
        self.assertEqual(self.lead.name, ANONYMIZED_NAME)

    def test_another_organizations_lead_is_not_found(self):
        other = make_owner(make_organization("Outra"))
        self.client.force_login(other.user)
        response = self.client.post(reverse("lead_anonymize", args=[self.lead.pk]))
        self.assertEqual(response.status_code, 404)
        self.lead.refresh_from_db()
        self.assertEqual(self.lead.name, "Ana Souza")



class LeadAnonymizeConfirmTests(TestCase):
    """The anonymize buttons ask for a confirmation that says what will happen (DAT-011)."""

    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.lead = Lead.objects.create(
            organization=self.agency, name="Ana Souza", contact="ana@example.com", stage="warm"
        )
        self.client.force_login(self.owner.user)

    def test_the_board_card_does_not_offer_it(self):
        # CRM-013, D-187: an action that cannot be undone sits on the lead page only.
        response = self.client.get(reverse("lead_board"))

        self.assertNotContains(response, reverse("lead_anonymize", args=[self.lead.pk]))

    def test_the_detail_button_explains_what_anonymizing_does_before_it_runs(self):
        response = self.client.get(reverse("lead_detail", args=[self.lead.pk]))

        self.assertContains(response, 'data-confirm="Anonymize this lead')
        self.assertContains(response, "Its stage and dates stay")
        self.assertContains(response, "cannot be undone")
