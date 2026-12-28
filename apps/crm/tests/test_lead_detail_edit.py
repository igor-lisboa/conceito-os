"""A lead has a detail page and can be edited; once anonymized it is read-only and cannot be anonymized again."""

from django.test import TestCase
from django.urls import reverse

from apps.accounts.roles import Role
from apps.core.testing import make_membership, make_organization, make_owner
from apps.crm.anonymize import anonymize_lead
from apps.crm.models import ANONYMIZED_NAME, Lead


class LeadDetailAndEditTests(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.lead = Lead.objects.create(
            organization=self.agency, name="Ana Souza", contact="ana@example.com",
            notes="Quer fazer 3 posts", next_action="Ligar", stage="warm",
        )
        self.client.force_login(self.owner.user)

    def test_the_detail_page_shows_the_lead_data(self):
        """CRM-012: the lead detail page shows the lead data."""
        response = self.client.get(reverse("lead_detail", args=[self.lead.pk]))

        self.assertContains(response, "Ana Souza")
        self.assertContains(response, "ana@example.com")
        self.assertContains(response, "Quer fazer 3 posts")
        self.assertContains(response, reverse("lead_edit", args=[self.lead.pk]))

    def test_the_board_links_each_lead_to_its_page(self):
        response = self.client.get(reverse("lead_board"))

        self.assertContains(response, reverse("lead_detail", args=[self.lead.pk]))

    def test_the_lead_can_be_edited(self):
        response = self.client.post(reverse("lead_edit", args=[self.lead.pk]), {
            "name": "Ana S. Souza", "fit": "medium", "owner": self.owner.pk,
            "lookup_date": "2026-12-01", "source": "referral", "stage": "closed", "contact": "11 99999-0000",
            "next_action": "", "next_action_date": "", "notes": "Fechou",
        })

        self.assertRedirects(response, reverse("lead_detail", args=[self.lead.pk]))
        self.lead.refresh_from_db()
        self.assertEqual((self.lead.name, self.lead.stage, self.lead.notes), ("Ana S. Souza", "closed", "Fechou"))

    def test_the_edit_form_is_not_offered_to_an_account_manager_without_crm_access(self):
        manager = make_membership(self.agency, Role.ACCOUNT_MANAGER)
        self.client.force_login(manager.user)

        self.assertEqual(self.client.get(reverse("lead_edit", args=[self.lead.pk])).status_code, 403)


class AnonymizedLeadTests(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.lead = Lead.objects.create(organization=self.agency, name="Ana Souza", contact="ana@example.com")
        anonymize_lead(self.owner, self.lead)
        self.client.force_login(self.owner.user)

    def test_the_board_does_not_offer_to_anonymize_it_again(self):
        response = self.client.get(reverse("lead_board"))

        self.assertNotContains(response, reverse("lead_anonymize", args=[self.lead.pk]))
        self.assertContains(response, "Anonymized lead")

    def test_the_detail_page_offers_no_edit_or_anonymize_action(self):
        response = self.client.get(reverse("lead_detail", args=[self.lead.pk]))

        self.assertNotContains(response, reverse("lead_edit", args=[self.lead.pk]))
        self.assertNotContains(response, reverse("lead_anonymize", args=[self.lead.pk]))
        self.assertNotContains(response, "ana@example.com")

    def test_an_anonymized_lead_cannot_be_edited(self):
        """CRM-013: an anonymized lead is read-only; its edit is refused."""
        response = self.client.post(reverse("lead_edit", args=[self.lead.pk]), {
            "name": "Voltou", "fit": "medium", "owner": self.owner.pk,
            "lookup_date": "2026-12-01", "source": "other", "stage": "to_contact",
        })

        self.assertRedirects(response, reverse("lead_detail", args=[self.lead.pk]), fetch_redirect_response=False)
        self.lead.refresh_from_db()
        self.assertEqual(self.lead.name, ANONYMIZED_NAME)

    def test_a_lead_named_like_the_marker_is_not_treated_as_anonymized(self):
        Lead.objects.create(organization=self.agency, name=ANONYMIZED_NAME)

        response = self.client.get(reverse("lead_board"))

        self.assertContains(response, reverse("lead_anonymize", args=[Lead.objects.exclude(pk=self.lead.pk).get().pk]))
