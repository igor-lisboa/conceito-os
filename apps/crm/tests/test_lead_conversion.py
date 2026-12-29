"""Converting a signed lead into a client (DLV-061; CRM-008, ONB-008, ONB-017; D-74)."""

from django.test import TestCase
from django.urls import reverse

from apps.accounts.roles import Role
from apps.clients.models import Client
from apps.core.exceptions import DomainError, Forbidden, NotFound
from apps.core.models import AuditEvent
from apps.core.testing import make_membership, make_organization, make_owner
from apps.crm.conversion import convert_lead
from apps.crm.models import Lead, LeadStage
from apps.onboarding.models import Checklist, ChecklistKind


class ConversionBase(TestCase):
    def setUp(self):
        self.agency = make_organization("Agência Sol")
        self.owner = make_owner(self.agency)
        self.manager = make_membership(self.agency, Role.ACCOUNT_MANAGER, username="gerente")
        self.creative = make_membership(self.agency, Role.CREATIVE, username="criativa")
        self.lead = Lead.objects.create(
            organization=self.agency, name="Clínica Sorriso", contact="Ana", stage=LeadStage.CLOSED.value
        )


class ConvertServiceTests(ConversionBase):
    def test_a_signed_lead_becomes_a_linked_client_with_its_onboarding(self):
        client = convert_lead(self.owner, self.lead)

        self.lead.refresh_from_db()
        self.assertEqual(self.lead.client, client)
        self.assertEqual(client.name, "Clínica Sorriso")
        self.assertEqual(client.contact_name, "Ana")
        onboarding = Checklist.objects.get(client=client, kind=ChecklistKind.ONBOARDING.value)
        self.assertEqual(onboarding.steps.count(), 13)  # ONB-017: started with the client
        event = AuditEvent.objects.get(action="lead.converted")
        self.assertEqual(event.metadata, {"client": str(client.pk)})

    def test_the_account_manager_with_crm_access_may_convert_too(self):
        self.manager.crm_access = True  # D-16: an owner grants CRM to an account manager
        self.manager.save()

        client = convert_lead(self.manager, self.lead)

        self.assertEqual(Lead.objects.get(pk=self.lead.pk).client, client)

    def test_a_lead_that_is_not_signed_yet_cannot_be_converted(self):
        self.lead.stage = LeadStage.WARM.value
        self.lead.save()

        with self.assertRaisesMessage(DomainError, "Move the lead to Contract signed first."):
            convert_lead(self.owner, self.lead)
        self.assertEqual(Client.objects.filter(name="Clínica Sorriso").count(), 0)

    def test_a_lead_converts_only_once(self):
        convert_lead(self.owner, self.lead)

        with self.assertRaisesMessage(DomainError, "This lead already has a client."):
            convert_lead(self.owner, self.lead)
        self.assertEqual(Client.objects.filter(name="Clínica Sorriso").count(), 1)

    def test_an_anonymized_lead_cannot_be_converted(self):
        self.lead.anonymized_at = self.lead.created_at
        self.lead.save()

        with self.assertRaisesMessage(DomainError, "An anonymized lead cannot be converted."):
            convert_lead(self.owner, self.lead)

    def test_a_duplicate_client_name_is_refused_and_the_lead_stays_unlinked(self):
        Client.objects.create(organization=self.agency, name="Clínica Sorriso")

        with self.assertRaises(DomainError):
            convert_lead(self.owner, self.lead)
        self.lead.refresh_from_db()
        self.assertIsNone(self.lead.client)

    def test_a_creative_cannot_convert(self):
        with self.assertRaises(Forbidden):
            convert_lead(self.creative, self.lead)

    def test_a_lead_of_another_organization_is_not_found(self):
        outsider = make_owner(make_organization("Outra Agência"))

        with self.assertRaises((NotFound, Forbidden)):
            convert_lead(outsider, self.lead)

    def test_declining_keeps_the_lead_in_the_column_without_a_client(self):
        self.lead.refresh_from_db()
        self.assertEqual(self.lead.stage, LeadStage.CLOSED.value)
        self.assertIsNone(self.lead.client)
        self.assertFalse(Client.objects.filter(name="Clínica Sorriso").exists())


class ConvertViewTests(ConversionBase):
    def test_the_convert_post_redirects_to_the_new_client(self):
        self.client.force_login(self.owner.user)

        response = self.client.post(reverse("lead_convert", args=[self.lead.pk]))

        client = Lead.objects.get(pk=self.lead.pk).client
        self.assertRedirects(response, reverse("client_detail", args=[client.pk]), fetch_redirect_response=False)

    def test_a_refused_conversion_goes_back_to_the_lead_with_the_message(self):
        self.lead.stage = LeadStage.HOT.value
        self.lead.save()
        self.client.force_login(self.owner.user)

        response = self.client.post(reverse("lead_convert", args=[self.lead.pk]), follow=True)

        self.assertContains(response, "Move the lead to Contract signed first.")
        self.assertIsNone(Lead.objects.get(pk=self.lead.pk).client)

    def test_a_creative_gets_403_on_the_post(self):
        self.client.force_login(self.creative.user)

        response = self.client.post(reverse("lead_convert", args=[self.lead.pk]))

        self.assertEqual(response.status_code, 403)

    def test_another_organizations_lead_is_404(self):
        self.client.force_login(make_owner(make_organization("Outra Agência")).user)

        response = self.client.post(reverse("lead_convert", args=[self.lead.pk]))

        self.assertEqual(response.status_code, 404)


class ConvertOfferTests(ConversionBase):
    def test_the_month_of_a_signed_lead_offers_the_conversion(self):
        # D-165: the signed lead's card is inside its month of the Contract signed column.
        self.client.force_login(self.owner.user)
        month = next(
            column["months"][0] for column in self.client.get(reverse("lead_board")).context["columns"]
            if column["months"]
        )

        response = self.client.get(month["url"], HTTP_X_REQUESTED_WITH="fetch")

        self.assertContains(response, reverse("lead_convert", args=[self.lead.pk]))
        self.assertContains(response, "Create client and start onboarding")

    def test_the_board_does_not_offer_it_on_other_columns(self):
        self.lead.stage = LeadStage.WARM.value
        self.lead.save()
        self.client.force_login(self.owner.user)

        response = self.client.get(reverse("lead_board"))

        self.assertNotContains(response, reverse("lead_convert", args=[self.lead.pk]))

    def test_the_lead_page_offers_the_conversion_then_links_the_client(self):
        self.client.force_login(self.owner.user)
        url = reverse("lead_detail", args=[self.lead.pk])
        self.assertContains(self.client.get(url), "Create client and start onboarding")

        convert_lead(self.owner, self.lead)

        page = self.client.get(url)
        self.assertNotContains(page, "Create client and start onboarding")
        self.assertContains(page, "Clínica Sorriso")
