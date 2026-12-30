"""Research, strategy and identity versions (STR-001 to STR-007, STR-009, BRD-001 to BRD-009, AI-010, DAT-005)."""

import datetime as dt

from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from apps.accounts.roles import Role
from apps.clients.models import Client, ClientAccess
from apps.core.exceptions import DomainError, Forbidden, NotFound
from apps.core.models import AuditEvent
from apps.core.testing import make_membership, make_organization, make_owner
from apps.core.timezones import company_today
from apps.notifications.models import Notification
from apps.strategy import dna, research, versions
from apps.strategy.documents import IDENTITY, STRATEGY, clean_pillars
from apps.strategy.models import IdentityVersion, ResearchClaim, StrategyVersion

COMPLETE = {"goals": "Vender mais", "value_proposition": "Pão de verdade", "instagram": "Reels da fornada",
            "pillars": "Bastidores: como o pão é feito\nReceitas"}
KEEP_IT = {"recommendation": "keep", "reason": "A marca é reconhecida"}


def redesign(*names):
    given = {"recommendation": "redesign", "reason": "O logo não se lê no celular"}
    for number, name in enumerate(names, start=1):
        given.update({f"direction{number}_name": name, f"direction{number}_rationale": "Combina com a loja",
                      f"direction{number}_colours": "Vinho #7A1F3D e creme"})
    return given


class Base(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.bakery = Client.objects.create(organization=self.agency, name="Padaria")
        self.creative = self.member(Role.CREATIVE, "bia")
        self.contact = self.member(Role.CLIENT, "rosa")

    def member(self, role, username, client=None):
        membership = make_membership(self.agency, role, username=username)
        ClientAccess.objects.create(
            organization=self.agency, client=client or self.bakery, membership=membership)
        return membership

    def draft(self, document, given):
        version = versions.start(self.creative, self.bakery, document)
        return versions.save(self.creative, self.bakery, document, version.pk, given, 0)

    def sent(self, document=STRATEGY, given=None):
        version = self.draft(document, given or COMPLETE)
        return versions.send(self.owner, self.bakery, document, version.pk)

    def answer(self, version, document=STRATEGY, by=None, **given):
        return versions.answer(by or self.contact, self.bakery, document, version.pk, **given)


class ResearchTests(Base):
    # STR-002
    def test_a_claim_without_source_or_date_cannot_be_a_fact(self):
        today = company_today(self.agency)
        for given in ({}, {"source": "Instagram"}, {"observed_on": today}):
            with self.subTest(given=given), self.assertRaises(DomainError):
                research.add_claim(self.creative, self.bakery, kind="fact", topic="channels", text="Pouco", **given)
        research.add_claim(self.creative, self.bakery, kind="hypothesis", topic="channels", text="Posta pouco")
        self.assertEqual(ResearchClaim.objects.get().kind, "hypothesis")

    # STR-002: the database refuses it too
    def test_the_database_has_the_same_rule(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            ResearchClaim.objects.create(
                organization=self.agency, client=self.bakery, kind="fact", topic="brand", text="Sem fonte")

    # STR-007
    def test_a_competitor_of_another_client_cannot_be_used(self):
        other = Client.objects.create(organization=self.agency, name="Clínica")
        rival = research.add_competitor(self.owner, other, name="Rival")
        with self.assertRaises(NotFound):
            research.add_claim(self.owner, self.bakery, kind="hypothesis", topic="competitors", text="x",
                               competitor_pk=rival.pk)
        with self.assertRaises(DomainError):
            research.add_competitor(self.owner, self.bakery, name="Rival", url="javascript:alert(1)")
        tomorrow = company_today(self.agency) + dt.timedelta(days=1)
        with self.assertRaises(DomainError):
            research.add_claim(self.owner, self.bakery, kind="fact", topic="brand", text="x", source="y",
                               observed_on=tomorrow)

    def test_a_refused_claim_keeps_what_was_typed(self):
        self.client.force_login(self.creative.user)
        response = self.client.post(reverse("client_research", args=[self.bakery.pk]), {
            "action": "claim", "kind": "fact", "topic": "brand", "text": "Texto que não pode sumir"})
        self.assertContains(response, "Texto que não pode sumir", status_code=400)


class VersionTests(Base):
    # STR-004, DAT-005
    def test_a_new_version_starts_from_the_last_one_and_never_overwrites_it(self):
        first = self.answer(self.sent(), approve=False, comment="Falta o Natal")
        second = versions.start(self.creative, self.bakery, STRATEGY)
        versions.save(self.creative, self.bakery, STRATEGY, second.pk, {**COMPLETE, "goals": "Natal"}, 0)

        first.refresh_from_db()
        self.assertEqual((first.number, first.content["goals"]), (1, "Vender mais"))
        self.assertEqual(StrategyVersion.objects.get(number=2).content["goals"], "Natal")
        with self.assertRaises(DomainError):
            versions.save(self.creative, self.bakery, STRATEGY, first.pk, COMPLETE, first.revision)
        with self.assertRaises(DomainError):  # one draft at a time
            versions.start(self.creative, self.bakery, STRATEGY)

    def test_two_people_do_not_overwrite_each_other(self):
        version = self.draft(STRATEGY, COMPLETE)
        with self.assertRaises(DomainError):
            versions.save(self.owner, self.bakery, STRATEGY, version.pk, {"goals": "Outro"}, 0)

    # STR-004: the internal approval belongs to the owner and the account managers
    def test_who_writes_does_not_send(self):
        version = self.draft(STRATEGY, COMPLETE)
        with self.assertRaises(Forbidden):
            versions.send(self.creative, self.bakery, STRATEGY, version.pk)

    # STR-003
    def test_an_incomplete_strategy_is_not_sent(self):
        version = self.draft(STRATEGY, {**COMPLETE, "pillars": ""})
        with self.assertRaises(DomainError):
            versions.send(self.owner, self.bakery, STRATEGY, version.pk)
        self.assertFalse(Notification.objects.exists())

    # STR-004 and "the client only sees published versions"
    def test_the_client_never_sees_a_draft_and_answers_what_was_sent(self):
        version = self.draft(STRATEGY, COMPLETE)
        self.client.force_login(self.contact.user)
        self.assertNotContains(self.client.get(reverse("portal_strategy")), "Vender mais")
        with self.assertRaises(NotFound):
            self.answer(version, approve=True)

        versions.send(self.owner, self.bakery, STRATEGY, version.pk)
        self.assertContains(self.client.get(reverse("portal_strategy")), "Vender mais")
        self.assertEqual(Notification.objects.get(kind="strategy_sent").recipient, self.contact.user)
        self.client.post(reverse("portal_strategy"), {
            "document": "strategy", "version": version.pk, "answer": "approve"})

        version.refresh_from_db()
        self.assertEqual((version.state, version.answered_by), ("approved", self.contact.user))
        self.assertEqual(Notification.objects.get(kind="strategy_approved").recipient, self.owner.user)
        self.assertTrue(AuditEvent.objects.filter(action="strategy.approved", actor=self.contact.user).exists())

    def test_changes_need_a_reason_and_an_answer_is_given_once(self):
        version = self.sent()
        with self.assertRaises(DomainError):
            self.answer(version, approve=False)
        self.answer(version, approve=False, comment="Mais receitas")
        with self.assertRaises(DomainError):
            self.answer(version, approve=True)

    # SEC-017
    def test_the_people_of_another_client_get_not_found(self):
        version = self.sent()
        other = Client.objects.create(organization=self.agency, name="Clínica")
        stranger = self.member(Role.CLIENT, "carla", client=other)
        with self.assertRaises(NotFound):
            self.answer(version, by=stranger, approve=True)
        self.client.force_login(stranger.user)
        response = self.client.post(reverse("portal_strategy"), {
            "document": "strategy", "version": version.pk, "answer": "approve"})
        self.assertEqual(response.status_code, 404)

    # PRO-009 applied to the strategy: an answer the team records says who and how
    def test_an_answer_recorded_by_the_team_keeps_its_evidence(self):
        version = self.sent()
        with self.assertRaises(DomainError):
            versions.record_answer(self.owner, self.bakery, STRATEGY, version.pk, approve=True, name="Rosa",
                                   evidence="")
        with self.assertRaises(Forbidden):
            versions.record_answer(self.creative, self.bakery, STRATEGY, version.pk, approve=True, name="Rosa",
                                   evidence="Reunião")
        version = versions.record_answer(self.owner, self.bakery, STRATEGY, version.pk, approve=True, name="Rosa",
                                         evidence="Reunião de 12/01")
        self.assertEqual((version.state, version.recorded_by, version.answered_by), ("approved", self.owner.user, None))

    def test_pillars_are_read_one_per_line(self):
        self.assertEqual(clean_pillars("Bastidores: como é: feito\n\n Receitas "), [
            {"name": "Bastidores", "description": "como é: feito"}, {"name": "Receitas", "description": ""}])
        for bad in ("a\nA", "\n".join(f"p{number}" for number in range(11)), "x" * 61):
            with self.subTest(bad=bad[:10]), self.assertRaises(DomainError):
                clean_pillars(bad)


class IdentityTests(Base):
    # BRD-005, BRD-006
    def test_the_recommendation_and_the_directions_agree(self):
        for given in ({}, {"recommendation": "keep"}, redesign("Artesanal"),
                      {**redesign("Artesanal", "Moderna"), "recommendation": "keep"},
                      {**KEEP_IT, "audit_bio": "problem"}):
            with self.subTest(given=given):
                IdentityVersion.objects.all().delete()
                version = self.draft(IDENTITY, given)
                with self.assertRaises(DomainError):
                    versions.send(self.owner, self.bakery, IDENTITY, version.pk)
        IdentityVersion.objects.all().delete()
        self.assertEqual(self.sent(IDENTITY, KEEP_IT).state, "sent")

    # BRD-006, BRD-007, BRD-009
    def test_the_client_chooses_a_direction_and_it_becomes_part_of_the_dna(self):
        version = self.sent(IDENTITY, redesign("Artesanal", "Moderna"))
        for choice in (None, "2", "-1", "x"):
            with self.subTest(choice=choice), self.assertRaises(DomainError):
                self.answer(version, IDENTITY, approve=True, direction=choice)
        self.answer(version, IDENTITY, approve=True, direction="1")

        memory = dna.dna_of(self.creative, self.bakery)
        self.assertEqual(memory["direction"]["name"], "Moderna")
        self.client.force_login(self.creative.user)
        page = self.client.get(reverse("client_dna", args=[self.bakery.pk]))
        self.assertContains(page, "#7A1F3D")

    def test_what_was_typed_comes_back_in_the_form(self):
        self.draft(IDENTITY, {**redesign("Artesanal"), "audit_bio": "problem", "audit_bio_note": "Sem link"})
        self.client.force_login(self.creative.user)
        page = self.client.get(reverse("client_identity", args=[self.bakery.pk]))
        for text in ("Artesanal", "Sem link", "O logo não se lê no celular"):
            self.assertContains(page, text)

    def test_a_link_that_is_not_a_web_address_is_refused(self):
        with self.assertRaises(DomainError):
            self.draft(IDENTITY, {**redesign("A"), "direction1_moodboard": "javascript:alert(1)"})


class DnaTests(Base):
    # AI-010, AI-011: only what exists, with where it comes from; freelancers read it, drafts stay out
    def test_a_freelancer_reads_approved_material_only(self):
        freelancer = self.member(Role.FREELANCER, "leo")
        self.draft(STRATEGY, COMPLETE)
        self.client.force_login(freelancer.user)

        page = self.client.get(reverse("client_dna", args=[self.bakery.pk]))

        self.assertContains(page, "N/D")
        self.assertNotContains(page, "Vender mais")
        for route in ("client_strategy", "client_research", "client_identity", "client_month_plan"):
            self.assertEqual(self.client.get(reverse(route, args=[self.bakery.pk])).status_code, 403)
