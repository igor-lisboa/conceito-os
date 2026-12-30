"""Why a lead declined, and the warning of a lead that may exist already (CRM-010, CRM-011; D-217)."""

from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from apps.core.testing import make_organization, make_owner
from apps.crm.anonymize import anonymize_lead
from apps.crm.duplicates import marks_of
from apps.crm.models import Lead, LeadMove


class Base(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.lead = Lead.objects.create(organization=self.agency, name="Ana", contact="ana@loja.com.br")
        self.client.force_login(self.owner.user)

    def data(self, **changes):
        return {"name": "Bia", "fit": "high", "owner": self.owner.pk, "lookup_date": "2026-12-01", "source": "other",
                "stage": "to_contact", "contact": "", **changes}


class DeclineReasonTests(Base):
    def move(self, **extra):
        return self.client.post(reverse("lead_stage", args=[self.lead.pk]), {"stage": "declined", **extra},
                                HTTP_X_REQUESTED_WITH="fetch")

    def test_the_board_refuses_the_move_without_a_reason(self):
        response = self.move(reason="  ")

        self.assertEqual((response.status_code, response.json()["message"]), (400, "Write why the lead declined."))
        self.assertFalse(LeadMove.objects.exists())

    def test_the_reason_is_kept_and_shown(self):
        self.assertEqual(self.move(reason="Sem verba este ano").status_code, 200)

        self.assertContains(self.client.get(reverse("lead_detail", args=[self.lead.pk])), "Sem verba este ano")
        self.lead.refresh_from_db()
        self.assertEqual((self.lead.stage, self.lead.decline_reason), ("declined", "Sem verba este ano"))

    def test_the_card_form_without_script_goes_to_the_page_with_the_field(self):
        response = self.client.post(reverse("lead_stage", args=[self.lead.pk]), {"stage": "declined"})

        self.assertRedirects(response, reverse("lead_detail", args=[self.lead.pk]))

    def test_the_lead_form_asks_for_it_too(self):
        response = self.client.post(reverse("lead_create"), self.data(stage="declined"))
        self.assertIn("decline_reason", response.context["form"].errors)

        response = self.client.post(reverse("lead_create"), self.data(stage="declined", decline_reason="Preço"))
        self.assertRedirects(response, reverse("lead_board"))

    def test_a_lead_that_declined_before_the_rule_can_still_be_edited(self):
        Lead.objects.filter(pk=self.lead.pk).update(stage="declined")

        response = self.client.post(reverse("lead_edit", args=[self.lead.pk]), self.data(stage="declined"))

        self.assertRedirects(response, reverse("lead_detail", args=[self.lead.pk]))

    def test_anonymizing_removes_it(self):
        self.move(reason="Ana disse que está sem verba")
        self.lead.refresh_from_db()
        anonymize_lead(self.owner, self.lead)

        self.lead.refresh_from_db()
        self.assertEqual(self.lead.decline_reason, "")


class MarksTests(SimpleTestCase):
    def test_what_identifies_a_contact(self):
        self.assertEqual(marks_of("Ana <Ana@Loja.com.br>"), {"email:ana@loja.com.br", "domain:loja.com.br"})
        self.assertEqual(marks_of("https://www.instagram.com/loja.da.ana/"), {"handle:loja.da.ana"})
        self.assertEqual(marks_of("@Loja.da.Ana"), {"handle:loja.da.ana"})
        self.assertEqual(marks_of("www.loja.com.br/contato"), {"domain:loja.com.br"})
        self.assertEqual(marks_of("ana@gmail.com"), {"email:ana@gmail.com"})
        self.assertEqual(marks_of("11 99999-0000"), set())


class DuplicateTests(Base):
    def add(self, contact, **extra):
        return self.client.post(reverse("lead_create"), self.data(contact=contact, **extra))

    def test_the_same_email_or_website_is_warned_about_and_nothing_is_saved(self):
        for contact in ("ANA@loja.com.br", "outra@loja.com.br", "https://loja.com.br"):
            response = self.add(contact)
            self.assertContains(response, "There may already be a lead for this contact:")
            self.assertContains(response, reverse("lead_detail", args=[self.lead.pk]))
        self.assertEqual(Lead.objects.count(), 1)

    def test_the_person_can_save_it_anyway(self):
        self.assertRedirects(self.add("ana@loja.com.br", not_duplicate="1"), reverse("lead_board"))
        self.assertEqual(Lead.objects.count(), 2)

    def test_leads_of_another_company_are_never_named(self):
        Lead.objects.create(organization=make_organization("Outra"), name="Segredo", contact="@bia")

        self.assertRedirects(self.add("@bia"), reverse("lead_board"))
