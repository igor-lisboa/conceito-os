"""AI drafts of a first message, with a provider that calls nobody
(CRM-004, CRM-005, CRM-007, CRM-009, CRM-020, AI-001, AI-003, AI-007, ARC-007, SEC-013; D-214)."""

import datetime as dt
from unittest.mock import patch

from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from apps.ai.models import AiCall
from apps.ai.providers import SimulatedProvider
from apps.core.testing import make_organization, make_owner
from apps.crm.anonymize import anonymize_lead
from apps.crm.models import Lead, OutreachDraft


class DraftTests(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.lead = Lead.objects.create(
            organization=self.agency, name="Ana Souza", contact="ana@example.com", rationale="A bio não tem link",
            lookup_date=dt.date(2026, 12, 20))
        self.client.force_login(self.owner.user)

    def act(self, action, text="", **extra):
        url = reverse("lead_draft", args=[self.lead.pk])
        return self.client.post(url, {"action": action, "text": text}, follow=True, **extra)

    def test_the_draft_is_written_from_the_rationale_and_keeps_its_date(self):
        response = self.act("write")

        draft = OutreachDraft.objects.get()
        self.assertIn("A bio não tem link", draft.text)
        self.assertEqual(draft.evidence_date, dt.date(2026, 12, 20))
        self.assertContains(response, "Written by the AI")
        self.assertContains(response, "Simulated")

    def test_the_provider_never_gets_the_name_or_the_contact(self):
        with patch.object(SimulatedProvider, "write", autospec=True, side_effect=SimulatedProvider.write) as write:
            self.act("write")

        sent = str(write.call_args.args[2])
        self.assertNotIn("Ana Souza", sent)
        self.assertNotIn("ana@example.com", sent)

    def test_without_a_rationale_nothing_is_asked(self):
        Lead.objects.filter(pk=self.lead.pk).update(rationale="")
        self.act("write")

        self.assertFalse(AiCall.objects.exists())

    def test_the_approval_is_recorded_and_the_text_is_closed(self):
        self.act("write")
        self.act("approve", "Oi, Ana!")

        draft = OutreachDraft.objects.get()
        self.assertEqual((draft.text, draft.approved_by), ("Oi, Ana!", self.owner.user))
        self.assertIsNotNone(draft.edited_at)
        self.act("save", "Outro texto")
        draft.refresh_from_db()
        self.assertEqual(draft.text, "Oi, Ana!")

    def test_saving_the_same_text_does_not_count_as_a_change(self):
        self.act("write")
        self.act("save", OutreachDraft.objects.get().text.replace("\n", "\r\n"))

        self.assertIsNone(OutreachDraft.objects.get().edited_at)

    def test_somebody_who_opted_out_gets_nothing(self):
        self.act("write")
        Lead.objects.filter(pk=self.lead.pk).update(opted_out_at=timezone.now())

        page = self.act("approve", "Oi")
        self.act("write")

        self.assertContains(page, "This person asked for no new contact")
        self.assertNotContains(page, "Approve message")
        self.assertIsNone(OutreachDraft.objects.get().approved_at)
        self.assertEqual(AiCall.objects.count(), 1)

    def test_a_failure_is_recorded_and_the_earlier_draft_stays(self):
        self.act("write")
        with patch.object(SimulatedProvider, "write", side_effect=TimeoutError), self.assertLogs("apps.ai", "ERROR"):
            response = self.act("write")

        self.assertContains(response, "The draft could not be written now.")
        self.assertEqual(OutreachDraft.objects.count(), 1)
        failed = AiCall.objects.get(worked=False)
        self.assertIsNone(failed.cost)

    @override_settings(AI_MONTHLY_CALLS=1)
    def test_the_monthly_limit_stops_new_requests(self):
        self.act("write")
        response = self.act("write")

        self.assertContains(response, "limit of AI texts")
        self.assertEqual(AiCall.objects.count(), 1)

    @override_settings(AI_PROVIDER="")
    def test_turned_off_there_is_no_section_and_no_address(self):
        self.assertNotContains(self.client.get(reverse("lead_detail", args=[self.lead.pk])), "First message")
        self.assertEqual(self.act("write").status_code, 404)

    def test_a_lead_of_another_company_does_not_exist(self):
        self.client.force_login(make_owner(make_organization("Outra")).user)

        self.assertEqual(self.act("write").status_code, 404)

    def test_anonymizing_the_lead_removes_its_drafts(self):
        self.act("write")
        anonymize_lead(self.owner, self.lead)

        self.assertFalse(OutreachDraft.objects.exists())
