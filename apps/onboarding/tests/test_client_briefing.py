"""The briefing the client fills in the portal (DLV-203; ONB-005, ONB-009, ONB-020; POR-004; D-200)."""

from django.test import SimpleTestCase, TestCase
from django.urls import reverse
from django.utils import translation

from apps.accounts.roles import Role
from apps.clients.models import Client, ClientAccess
from apps.core.exceptions import DomainError, Forbidden, NotFound
from apps.core.models import AuditEvent
from apps.core.testing import make_membership, make_organization, make_owner
from apps.notifications.models import Notification
from apps.onboarding import briefing
from apps.onboarding.briefing_questions import QUESTIONS, SECTIONS
from apps.onboarding.models import Briefing, BriefingVersion
from apps.tasks.models import Task

COMPLETE = {"goal": "sell", "sells_to": "people", "audience_people": "Vizinhos", "products": "Pão"}


class QuestionTests(SimpleTestCase):
    def test_the_seven_topics_of_the_spec_are_there(self):
        self.assertEqual([key for key, _label, _questions in SECTIONS],
                         ["goals", "audience", "tone", "competitors", "products", "channels", "files"])

    def test_a_question_depends_only_on_an_earlier_one_and_on_real_options(self):
        seen = {}
        for question in QUESTIONS:
            if question.needs:
                key, opening = question.needs
                self.assertTrue(set(opening) <= seen[key], question.key)
            self.assertNotIn(question.key, seen)
            seen[question.key] = {code for code, _label in question.options}

    def test_an_answer_whose_question_is_not_asked_is_dropped(self):
        answers = briefing.clean_answers({**COMPLETE, "goal_launch": "Panetone", "audience_companies": "Hotéis"})

        self.assertEqual(answers, COMPLETE)

    def test_unknown_options_and_unknown_questions_are_dropped(self):
        answers = briefing.clean_answers({"goal": "hack", "channels": ["instagram", "orkut"], "admin": "yes"})

        self.assertEqual(answers, {"channels": ["instagram"]})

    def test_only_the_asked_required_questions_are_missing(self):
        self.assertEqual(briefing.missing({}), ["goal", "sells_to", "products"])
        self.assertEqual(briefing.missing({**COMPLETE, "has_files": "yes"}), ["files"])

    # ONB-007
    def test_the_files_question_says_never_to_write_a_password(self):
        files = next(question for question in QUESTIONS if question.key == "files")

        with translation.override("en"):
            self.assertIn("password", files.help)


class BriefingBase(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.bakery = Client.objects.create(organization=self.agency, name="Padaria")
        self.clinic = Client.objects.create(organization=self.agency, name="Clínica")
        self.contact = self.member(Role.CLIENT, "contato", self.bakery)
        self.manager = self.member(Role.ACCOUNT_MANAGER, "gerente", self.bakery)
        self.url = reverse("portal_briefing")

    def member(self, role, username, client):
        membership = make_membership(self.agency, role, username=username)
        ClientAccess.objects.create(organization=self.agency, client=client, membership=membership)
        return membership

    def send(self, revision=0, **changes):
        return briefing.send(self.contact, self.bakery, {**COMPLETE, **changes}, revision)


class SendTests(BriefingBase):
    def test_the_first_send_makes_one_version_one_task_and_tells_the_team(self):
        outsider = self.member(Role.ACCOUNT_MANAGER, "outra-gerente", self.clinic)

        version = self.send()

        self.assertEqual((version.number, version.answers, version.sent_by), (1, COMPLETE, self.contact.user))
        task = Task.objects.get(client=self.bakery)  # ONB-009
        self.assertIsNotNone(task.due_date)
        self.assertIsNone(task.owner)
        told = set(Notification.objects.filter(kind="briefing_sent").values_list("recipient_id", flat=True))
        self.assertEqual(told, {self.owner.user_id, self.manager.user_id})
        self.assertNotIn(outsider.user_id, told)

    def test_sending_again_keeps_the_old_version_and_makes_no_second_task(self):
        self.send()

        self.send(revision=1, products="Pão e bolo")

        self.assertEqual([v.answers["products"] for v in BriefingVersion.objects.all()], ["Pão e bolo", "Pão"])
        self.assertEqual(Task.objects.filter(client=self.bakery).count(), 1)

    def test_sending_the_same_answers_twice_is_refused(self):
        self.send()

        with self.assertRaisesMessage(DomainError, "Nothing changed"):
            self.send(revision=1)

        self.assertEqual(BriefingVersion.objects.count(), 1)

    def test_a_briefing_with_open_questions_is_kept_as_a_draft_and_not_sent(self):
        with self.assertRaises(briefing.MissingAnswers) as caught:
            self.send(products="")

        self.assertEqual(caught.exception.keys, ["products"])
        self.assertEqual(Briefing.objects.get().answers["audience_people"], "Vizinhos")
        self.assertFalse(BriefingVersion.objects.exists())
        self.assertFalse(Task.objects.exists())

    def test_two_people_never_overwrite_each_other(self):
        briefing.save_draft(self.contact, self.bakery, {"products": "Pão"}, 0)

        with self.assertRaisesMessage(DomainError, "Someone else changed"):
            briefing.save_draft(self.contact, self.bakery, {"products": "Bolo"}, 0)

        self.assertEqual(Briefing.objects.get().answers, {"products": "Pão"})

    def test_a_long_answer_is_refused(self):
        with self.assertRaisesMessage(DomainError, "too long"):
            self.send(products="x" * 2001)

    def test_the_audit_trail_says_that_it_was_sent_and_never_what_was_answered(self):
        self.send()

        event = AuditEvent.objects.get(action="briefing.sent")
        self.assertEqual(event.metadata, {"version": 1})


class AccessTests(BriefingBase):
    def test_another_client_and_the_team_cannot_write_it(self):
        with self.assertRaises(NotFound):
            briefing.save_draft(self.contact, self.clinic, COMPLETE, 0)
        with self.assertRaises(Forbidden):
            briefing.save_draft(self.owner, self.bakery, COMPLETE, 0)

        self.client.force_login(self.contact.user)
        for answer in (self.client.get(self.url, {"client": self.clinic.pk}),
                       self.client.post(f"{self.url}?client={self.clinic.pk}", COMPLETE)):
            self.assertEqual(answer.status_code, 404)
        self.assertFalse(Briefing.objects.exists())

    def test_the_team_reads_what_was_sent_and_never_the_draft(self):
        self.send()
        briefing.save_draft(self.contact, self.bakery, {**COMPLETE, "products": "Rascunho secreto"}, 1)
        self.client.force_login(self.manager.user)

        page = self.client.get(reverse("client_answers", args=[self.bakery.pk]))

        self.assertContains(page, "Vizinhos")
        self.assertNotContains(page, "Rascunho secreto")

    def test_a_client_person_and_a_manager_of_another_client_do_not_open_the_team_page(self):
        url = reverse("client_answers", args=[self.bakery.pk])
        self.client.force_login(self.contact.user)
        self.assertEqual(self.client.get(url).status_code, 403)
        self.client.force_login(self.member(Role.ACCOUNT_MANAGER, "outra", self.clinic).user)
        self.assertEqual(self.client.get(url).status_code, 404)


class PageTests(BriefingBase):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.contact.user)

    def test_a_refused_send_shows_what_is_missing_and_keeps_the_text(self):
        page = self.client.post(self.url, {**COMPLETE, "products": "", "revision": "0", "action": "send"})

        self.assertContains(page, 'aria-describedby="error-products"')
        self.assertContains(page, "Vizinhos")
        self.assertContains(page, 'name="revision" value="1"')

    def test_a_conflict_keeps_the_text_on_the_page(self):
        briefing.save_draft(self.contact, self.bakery, {"products": "Pão"}, 0)

        page = self.client.post(self.url, {"products": "Bolo de fubá", "revision": "0", "action": "draft"})

        self.assertContains(page, "Bolo de fubá")
        self.assertContains(page, 'name="revision" value="0"')

    def test_send_then_change_shows_that_there_is_something_unsent(self):
        self.client.post(self.url, {**COMPLETE, "revision": "0", "action": "send"})
        self.client.post(self.url, {**COMPLETE, "products": "Bolo", "revision": "1", "action": "draft"})

        page = self.client.get(self.url)

        self.assertTrue(page.context["has_unsent_changes"])
        self.assertEqual(page.context["last_sent"].number, 1)

    def test_a_person_of_two_brands_chooses_which_one(self):
        ClientAccess.objects.create(organization=self.agency, client=self.clinic, membership=self.contact)

        page = self.client.get(self.url, {"client": self.bakery.pk})

        self.assertEqual(page.context["client"], self.bakery)
        self.assertContains(page, f"?client={self.clinic.pk}")

    def test_the_team_page_shows_older_versions_and_refuses_one_that_does_not_exist(self):
        self.send()
        self.send(revision=1, products="Bolo")
        self.client.force_login(self.owner.user)
        url = reverse("client_answers", args=[self.bakery.pk])

        self.assertContains(self.client.get(url), "Bolo")
        self.assertContains(self.client.get(url, {"version": "1"}), "Pão")
        self.assertEqual(self.client.get(url, {"version": "9"}).status_code, 404)

    def test_a_link_in_an_answer_is_escaped_and_opens_only_web_addresses(self):
        self.send(has_files="yes", files='https://example.com/a <script>x</script> javascript:alert(1)')
        self.client.force_login(self.owner.user)

        page = self.client.get(reverse("client_answers", args=[self.bakery.pk]))

        self.assertContains(page, 'href="https://example.com/a"')
        self.assertNotContains(page, "<script>x")
        self.assertNotContains(page, 'href="javascript')
