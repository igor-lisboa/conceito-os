"""A lead records its source, lookup date, fit, owner and rationale (CRM-003, D-123)."""

from django.test import TestCase
from django.urls import reverse

from apps.accounts.roles import Role
from apps.core.testing import make_membership, make_organization, make_owner
from apps.core.timezones import company_today
from apps.crm.anonymize import anonymize_lead
from apps.crm.models import Lead


class LeadResearchFieldTests(TestCase):
    def setUp(self):
        self.agency = make_organization("Agência Pesquisa")
        self.owner = make_owner(self.agency)
        self.manager = make_membership(self.agency, Role.ACCOUNT_MANAGER)
        self.manager.crm_access = True  # D-16: CRM is granted per person by an owner
        self.manager.save(update_fields=["crm_access"])
        self.creative = make_membership(self.agency, Role.CREATIVE)
        self.client.force_login(self.owner.user)

    def payload(self, **overrides):
        data = {
            "name": "Clínica Sorriso", "source": "referral", "stage": "to_contact", "contact": "",
            "next_action": "", "notes": "", "lookup_date": "2026-12-01", "fit": "high",
            "owner": self.manager.pk, "rationale": "Indicada pela padaria; mesma faixa de público.",
        }
        data.update(overrides)
        return data

    def test_a_new_lead_form_starts_with_today_and_the_person_adding_it(self):
        response = self.client.get(reverse("lead_create"))

        form = response.context["form"]
        self.assertEqual(form.initial["lookup_date"], company_today(self.agency))
        self.assertEqual(form.initial["owner"], self.owner.pk)

    # CRM-009, DAT-004
    def test_a_lead_saves_its_lookup_date_fit_owner_and_rationale(self):
        self.client.post(reverse("lead_create"), self.payload())

        lead = Lead.objects.get(name="Clínica Sorriso")
        self.assertEqual(str(lead.lookup_date), "2026-12-01")
        self.assertEqual(lead.fit, "high")
        self.assertEqual(lead.owner, self.manager)
        self.assertEqual(lead.rationale, "Indicada pela padaria; mesma faixa de público.")

    def test_the_fit_is_required_and_nothing_is_saved_without_it(self):
        response = self.client.post(reverse("lead_create"), self.payload(fit=""))

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["form"].errors.get("fit"))
        self.assertFalse(Lead.objects.filter(name="Clínica Sorriso").exists())

    def test_the_owner_is_required(self):
        response = self.client.post(reverse("lead_create"), self.payload(owner=""))

        self.assertTrue(response.context["form"].errors.get("owner"))
        self.assertFalse(Lead.objects.filter(name="Clínica Sorriso").exists())

    def test_the_owner_must_be_someone_who_can_see_the_crm(self):
        response = self.client.post(reverse("lead_create"), self.payload(owner=self.creative.pk))

        self.assertTrue(response.context["form"].errors.get("owner"))
        self.assertFalse(Lead.objects.filter(name="Clínica Sorriso").exists())

    def test_an_owner_from_another_agency_is_refused(self):
        outsider = make_owner(make_organization("Outra Agência"))

        response = self.client.post(reverse("lead_create"), self.payload(owner=outsider.pk))

        self.assertTrue(response.context["form"].errors.get("owner"))

    def test_the_rationale_is_optional(self):
        self.client.post(reverse("lead_create"), self.payload(rationale=""))

        self.assertTrue(Lead.objects.filter(name="Clínica Sorriso", rationale="").exists())

    def test_anonymizing_clears_the_rationale_and_keeps_fit_and_owner(self):
        self.client.post(reverse("lead_create"), self.payload())
        lead = Lead.objects.get(name="Clínica Sorriso")

        anonymize_lead(self.owner, lead)

        lead.refresh_from_db()
        self.assertEqual(lead.rationale, "")
        self.assertEqual(lead.fit, "high")
        self.assertEqual(lead.owner, self.manager)

    def test_a_lead_from_before_these_fields_shows_n_d(self):
        legacy = Lead.objects.create(organization=self.agency, name="Lead antigo")

        response = self.client.get(reverse("lead_detail", args=[legacy.pk]))

        self.assertContains(response, "Lookup date")
        self.assertContains(response, "N/D", count=7)  # every empty fact says so, not only the three new fields

    def test_an_old_lead_without_a_fit_is_not_given_one_by_its_form(self):
        lead = Lead.objects.create(organization=self.agency, name="Antiga", fit="")
        form = self.client.get(reverse("lead_edit", args=[lead.pk])).context["form"]
        self.assertEqual(form.fields["fit"].choices[0][0], "")
