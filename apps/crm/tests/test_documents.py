"""Proposal and contract texts (DLV-204; ONB-001 to ONB-004, ONB-021; D-07, D-109, D-201)."""

import datetime as dt

from django.test import TestCase
from django.urls import reverse

from apps.accounts.roles import Role
from apps.clients.models import Client, ClientAccess
from apps.core.exceptions import DomainError, Forbidden, NotFound
from apps.core.models import AuditEvent
from apps.core.testing import make_membership, make_organization, make_owner
from apps.core.timezones import company_today
from apps.crm import documents
from apps.crm.anonymize import anonymize_lead
from apps.crm.data_export import export_lead_data
from apps.crm.models import Lead, Proposal, ProposalDocument

PROPOSAL, CONTRACT = documents.PROPOSAL, documents.CONTRACT


class DocumentsBase(TestCase):
    def setUp(self):
        self.agency = make_organization("Conceito")
        self.owner = make_owner(self.agency)
        self.manager = make_membership(self.agency, Role.ACCOUNT_MANAGER, username="gerente")
        self.manager.crm_access = True
        self.manager.save()
        self.bakery = Client.objects.create(organization=self.agency, name="Padaria", legal_name="Padaria Ltda")
        self.proposal = Proposal.objects.create(
            organization=self.agency, title="Plano anual", amount=1500, client=self.bakery)
        self.today = company_today(self.agency)

    def template(self, kind=PROPOSAL, reviewed=True, **sections):
        sections = sections or ({"goals": "Crescer"} if kind == PROPOSAL else {"text": "Contrato com {legal_name}"})
        template = documents.save_template(self.owner, kind, "Modelo", sections)
        if kind == CONTRACT and reviewed:
            documents.record_review(self.owner, template, "Dra. Ana, OAB 1", self.today)
        return template

    def draft(self, kind=PROPOSAL):
        return documents.start_version(self.owner, self.proposal, kind, self.template(kind))

    def sent(self, kind=PROPOSAL, days_ago=3, **options):
        return documents.record_sent(self.owner, self.draft(kind), self.today - dt.timedelta(days=days_ago), **options)


class TemplateTests(DocumentsBase):
    # ONB-001
    def test_a_proposal_has_the_seven_sections_of_the_spec(self):
        self.assertEqual([key for key, _label in documents.SECTIONS[PROPOSAL]],
                         ["diagnosis", "goals", "deliverables", "limits", "pricing", "terms", "next_steps"])

    # ONB-003
    def test_a_contract_template_is_used_only_after_a_legal_review(self):
        template = self.template(CONTRACT, reviewed=False)

        with self.assertRaisesMessage(DomainError, "legal professional"):
            documents.start_version(self.owner, self.proposal, CONTRACT, template)

        documents.record_review(self.owner, template, "Dra. Ana", self.today)
        self.assertEqual(documents.start_version(self.owner, self.proposal, CONTRACT, template).number, 1)

    def test_changing_the_text_of_a_reviewed_contract_asks_for_a_new_review(self):
        template = self.template(CONTRACT)

        documents.save_template(self.owner, CONTRACT, "Só o nome", template.sections, template)
        self.assertTrue(template.is_ready)
        documents.save_template(self.owner, CONTRACT, "Modelo", {"text": "Outra cláusula"}, template)

        template.refresh_from_db()
        self.assertFalse(template.is_ready)

    def test_a_template_change_or_deletion_never_changes_a_document(self):
        template = self.template()
        document = documents.start_version(self.owner, self.proposal, PROPOSAL, template)

        documents.save_template(self.owner, PROPOSAL, "Modelo", {"goals": "Outra coisa"}, template)
        documents.delete_template(self.owner, template)

        document.refresh_from_db()
        self.assertEqual(document.sections, {"goals": "Crescer"})
        self.assertFalse(documents.templates(self.owner).exists())


class VersionTests(DocumentsBase):
    def test_known_values_go_in_and_unknown_ones_stay_open_and_stop_the_sending(self):
        template = self.template(goals="{client} ({legal_name}), {cnpj}: {amount}, por {agency}")
        document = documents.start_version(self.owner, self.proposal, PROPOSAL, template)

        self.assertEqual(document.sections["goals"], "Padaria (Padaria Ltda), {cnpj}: R$ 1.500,00, por Conceito")
        with self.assertRaisesMessage(DomainError, "{cnpj}"):
            documents.record_sent(self.owner, document, self.today)

    def test_a_sent_version_never_changes_and_the_next_one_starts_from_it(self):
        first = self.sent()
        with self.assertRaisesMessage(DomainError, "cannot change"):
            documents.save_draft(self.owner, first, {"goals": "Outro"})

        second = documents.start_version(self.owner, self.proposal, PROPOSAL)
        documents.save_draft(self.owner, second, {"goals": "Outro"})

        first.refresh_from_db()
        self.assertEqual((first.sections, second.number), ({"goals": "Crescer"}, 2))

    def test_there_is_one_draft_at_a_time(self):
        self.draft()

        with self.assertRaisesMessage(DomainError, "already a draft"):
            documents.start_version(self.owner, self.proposal, PROPOSAL)

    # ONB-002
    def test_sent_and_accepted_are_recorded_with_who_and_when_and_move_the_proposal(self):
        document = self.sent()
        self.proposal.refresh_from_db()
        self.assertEqual((self.proposal.status, document.sent_by), ("sent", self.owner.user))

        document = documents.record_answer(self.owner, document, accepted=True, name="Dona Rosa", on=self.today)

        self.proposal.refresh_from_db()
        self.assertEqual(self.proposal.status, "accepted")
        self.assertEqual((document.answered_by, document.answered_on, document.recorded_by),
                         ("Dona Rosa", self.today, self.owner.user))
        self.assertEqual(
            set(AuditEvent.objects.filter(entity_type="ProposalDocument").values_list("action", flat=True)),
            {"proposal.document_created", "proposal.document_sent", "proposal.document_answered"})

    def test_an_answer_needs_a_sent_version_a_name_and_a_possible_date_and_comes_once(self):
        draft = self.draft()
        with self.assertRaisesMessage(DomainError, "sent first"):
            documents.record_answer(self.owner, draft, accepted=True, name="Rosa", on=self.today)
        document = documents.record_sent(self.owner, draft, self.today)
        for name, on in (("", self.today), ("Rosa", None), ("Rosa", self.today - dt.timedelta(days=1)),
                         ("Rosa", self.today + dt.timedelta(days=1))):
            with self.assertRaises(DomainError):
                documents.record_answer(self.owner, document, accepted=True, name=name, on=on)
        documents.record_answer(self.owner, document, accepted=False, name="Rosa", on=self.today)

        with self.assertRaisesMessage(DomainError, "already recorded"):
            documents.record_answer(self.owner, document, accepted=True, name="Rosa", on=self.today)

    # ONB-004
    def test_a_signed_contract_keeps_a_link_and_does_not_touch_the_proposal_status(self):
        contract = self.sent(CONTRACT)
        with self.assertRaisesMessage(DomainError, "valid web address"):
            documents.record_answer(
                self.owner, contract, accepted=True, name="Rosa", on=self.today, signed_url="javascript:alert(1)")

        contract = documents.record_answer(
            self.owner, contract, accepted=True, name="Rosa", on=self.today, signed_url="https://example.com/c.pdf")

        self.proposal.refresh_from_db()
        self.assertEqual((contract.signed_url, self.proposal.status), ("https://example.com/c.pdf", "draft"))


class AccessTests(DocumentsBase):
    def test_a_manager_with_crm_access_works_on_proposals_and_never_on_contracts(self):
        contract, template = self.draft(CONTRACT), self.template(CONTRACT)

        self.assertEqual(documents.start_version(self.manager, self.proposal, PROPOSAL).number, 1)
        with self.assertRaises(NotFound):
            documents.document_of(self.manager, contract.pk)
        with self.assertRaises(NotFound):
            documents.template_of(self.manager, template.pk)
        with self.assertRaises(Forbidden):
            documents.start_version(self.manager, self.proposal, CONTRACT, template)

        self.client.force_login(self.manager.user)
        page = self.client.get(reverse("proposal_detail", args=[self.proposal.pk]))
        self.assertNotContains(page, "documents-contract")
        self.assertEqual(self.client.get(reverse("proposal_document", args=[contract.pk])).status_code, 404)

    def test_another_agency_finds_nothing(self):
        document, template = self.draft(), self.template()
        other = make_membership(make_organization("Outra"), Role.OWNER, username="outra-dona")
        self.client.force_login(other.user)

        for name, pk in (("proposal_detail", self.proposal.pk), ("proposal_document", document.pk),
                         ("proposal_document_print", document.pk), ("document_template", template.pk)):
            self.assertEqual(self.client.get(reverse(name, args=[pk])).status_code, 404, name)
        answer = self.client.post(reverse("proposal_document_sent", args=[document.pk]), {"on": self.today})
        self.assertEqual(answer.status_code, 404)

    def test_the_client_reads_only_what_was_put_in_the_portal_of_the_own_brand(self):
        contact = make_membership(self.agency, Role.CLIENT, username="contato")
        ClientAccess.objects.create(organization=self.agency, client=self.bakery, membership=contact)
        shown = self.sent(in_portal=True)
        hidden = documents.start_version(self.owner, self.proposal, PROPOSAL)
        clinic = Client.objects.create(organization=self.agency, name="Clínica")
        foreign = ProposalDocument.objects.create(
            organization=self.agency, kind=PROPOSAL, number=1, sent_on=self.today, in_portal=True,
            proposal=Proposal.objects.create(organization=self.agency, title="Da clínica", amount=1, client=clinic))
        self.client.force_login(contact.user)

        self.assertContains(self.client.get(reverse("portal_document", args=[shown.pk])), "Crescer")
        for document in (hidden, foreign):
            self.assertEqual(self.client.get(reverse("portal_document", args=[document.pk])).status_code, 404)
        files = self.client.get(reverse("portal_files"))
        self.assertContains(files, "Plano anual")
        self.assertNotContains(files, "Da clínica")
        self.assertEqual(self.client.get(reverse("proposal_document", args=[shown.pk])).status_code, 403)

    def test_a_lead_without_a_client_has_no_portal(self):
        self.proposal.client = None
        self.proposal.save()

        with self.assertRaisesMessage(DomainError, "Only a client has a portal"):
            self.sent(in_portal=True)


class PageTests(DocumentsBase):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.owner.user)

    def test_from_a_template_to_the_accepted_proposal(self):
        template = self.template()
        page = self.client.post(reverse("proposal_document_start", args=[self.proposal.pk]),
                                {"kind": PROPOSAL, "template": template.pk}, follow=True)
        document = ProposalDocument.objects.get()
        self.assertContains(page, "Crescer")
        self.client.post(reverse("proposal_document", args=[document.pk]), {"goals": "Vender <b>mais</b>"})

        printed = self.client.get(reverse("proposal_document_print", args=[document.pk]))
        self.assertContains(printed, "Vender &lt;b&gt;mais")
        self.assertContains(printed, 'class="draft"')

        self.client.post(reverse("proposal_document_sent", args=[document.pk]), {"on": self.today.isoformat()})
        self.client.post(reverse("proposal_document_answer", args=[document.pk]),
                         {"answer": "accepted", "name": "Dona Rosa", "on": self.today.isoformat()})
        self.assertContains(self.client.get(reverse("proposal_detail", args=[self.proposal.pk])), "Dona Rosa")

    def test_a_refused_save_keeps_what_was_typed(self):
        page = self.client.post(reverse("document_template_create"), {"name": "", "goals": "Texto longo"})

        self.assertContains(page, "Texto longo")

    def test_a_wrong_date_is_a_message_and_not_an_error(self):
        document = self.draft()

        for bad in ("", "amanhã", "2026-02-31"):
            answer = self.client.post(reverse("proposal_document_sent", args=[document.pk]), {"on": bad})
            self.assertEqual(answer.status_code, 302)
        document.refresh_from_db()
        self.assertTrue(document.is_draft)


class PersonalDataTests(DocumentsBase):
    def lead_with_document(self, **lead):
        self.lead = Lead.objects.create(organization=self.agency, name="Rosa Lima", contact="rosa@x.com", **lead)
        self.proposal.client, self.proposal.lead = None, self.lead
        self.proposal.save()
        document = documents.start_version(
            self.owner, self.proposal, PROPOSAL, self.template(goals="Para {client}, {contact}"))
        document = documents.record_sent(self.owner, document, self.today)
        return documents.record_answer(self.owner, document, accepted=True, name="Rosa Lima", on=self.today,
                                       signed_url="https://example.com/rosa.pdf")

    # DAT-011
    def test_anonymizing_a_lead_cleans_its_documents(self):
        document = self.lead_with_document()

        anonymize_lead(self.owner, self.lead)

        document.refresh_from_db()
        self.assertNotIn("Rosa", str(document.sections) + document.answered_by + document.signed_url)
        self.assertNotIn("rosa@x.com", document.sections["goals"])

    def test_the_documents_of_a_lead_that_became_a_client_stay(self):
        document = self.lead_with_document(client=self.bakery)

        anonymize_lead(self.owner, self.lead)

        document.refresh_from_db()
        self.assertEqual(document.answered_by, "Rosa Lima")

    # SEC-009
    def test_the_copy_of_a_leads_data_has_the_documents(self):
        self.lead_with_document()

        self.assertEqual(export_lead_data(self.owner, self.lead)["documents"][0]["answered_by"], "Rosa Lima")
