"""The client's general chat (DLV-045; POR-024, POR-018, POR-025, SEC-017; NTF-014).

One chat per client, written by the client's people (signed in or through the link) and by the team members who
can see that client. A client never sees another client's chat, and internal notes never reach it.
"""

from django.urls import reverse

from apps.accounts.roles import Role
from apps.clients.models import Client, ClientAccess
from apps.core.testing import make_membership
from apps.notifications.models import Notification
from apps.portal import links
from apps.portal.general_chat import add_general_message
from apps.portal.models import ClientChatMessage
from apps.portal.tests.test_review_page import ReviewTestBase
from apps.production.comments import add_comment

UA = "Mozilla/5.0 (general chat test)"


class GeneralChatTestBase(ReviewTestBase):
    def setUp(self):
        super().setUp()
        self.manager = make_membership(self.agency, Role.ACCOUNT_MANAGER, username="gestora-padaria")
        ClientAccess.objects.create(organization=self.agency, client=self.bakery, membership=self.manager)
        self.freelancer = make_membership(self.agency, Role.FREELANCER, username="freela-sem-acesso")


class SignedInGeneralChatTests(GeneralChatTestBase):
    def test_a_client_person_writes_and_the_team_reads_it_on_the_client_chat(self):
        self.client.force_login(self.person.user)
        self.client.post(reverse("portal_general_comment", args=[self.bakery.pk]), {"body": "Podemos mudar a data?"})

        self.client.force_login(self.owner.user)
        response = self.client.get(reverse("client_chat", args=[self.bakery.pk]))
        self.assertContains(response, "Podemos mudar a data?")

    def test_a_team_message_is_seen_by_the_client_on_the_review_page(self):
        self.client.force_login(self.owner.user)
        self.client.post(reverse("client_chat", args=[self.bakery.pk]), {"body": "Sim, combinado"})

        self.client.force_login(self.person.user)
        response = self.client.get(reverse("portal_list"))
        self.assertContains(response, "General chat")
        self.assertContains(response, "Sim, combinado")

    def test_the_review_page_polls_the_general_chat(self):
        self.client.force_login(self.person.user)
        response = self.client.get(reverse("portal_list"))
        self.assertContains(response, reverse("portal_general_chat_thread", args=[self.bakery.pk]))

    def test_the_thread_fragment_is_the_chat_only(self):
        add_general_message(self.bakery, "Mensagem do chat", author=self.owner.user)
        self.client.force_login(self.person.user)

        response = self.client.get(reverse("portal_general_chat_thread", args=[self.bakery.pk]))

        self.assertContains(response, "Mensagem do chat")
        self.assertNotContains(response, "<html")

    def test_internal_notes_never_reach_the_general_chat(self):
        add_comment(self.bakery_piece, self.owner.user, "segredo-da-equipe")
        self.client.force_login(self.person.user)

        for url in (reverse("portal_list"), reverse("portal_general_chat_thread", args=[self.bakery.pk])):
            self.assertNotContains(self.client.get(url), "segredo-da-equipe")

    def test_another_clients_general_chat_is_not_found_or_shown(self):
        clinic_chat = Client.objects.get(name="Clínica")
        add_general_message(clinic_chat, "chat-da-clinica", author=self.owner.user)
        self.client.force_login(self.person.user)

        self.assertEqual(self.client.post(reverse("portal_general_comment", args=[clinic_chat.pk]),
                                          {"body": "oi"}).status_code, 404)
        self.assertEqual(self.client.get(reverse("portal_general_chat_thread", args=[clinic_chat.pk])).status_code,
                         404)
        self.assertNotContains(self.client.get(reverse("portal_list")), "chat-da-clinica")

    def test_the_team_chat_page_needs_access_to_the_client(self):
        self.client.force_login(self.freelancer.user)

        self.assertEqual(self.client.get(reverse("client_chat", args=[self.bakery.pk])).status_code, 404)
        post = self.client.post(reverse("client_chat", args=[self.bakery.pk]), {"body": "x"})
        self.assertEqual(post.status_code, 404)

    def test_a_client_person_cannot_open_the_team_chat_page(self):
        self.client.force_login(self.person.user)

        self.assertIn(self.client.get(reverse("client_chat", args=[self.bakery.pk])).status_code, (403, 404))

    def test_an_empty_message_is_refused(self):
        self.client.force_login(self.person.user)

        self.client.post(reverse("portal_general_comment", args=[self.bakery.pk]), {"body": "   "})

        self.assertFalse(ClientChatMessage.objects.exists())


class LinkGeneralChatTests(GeneralChatTestBase):
    def setUp(self):
        super().setUp()
        self.link = links.create_link(self.owner, self.bakery)
        self.post_url = reverse("approval_link_general_chat", args=[self.link.token, self.bakery.pk])
        self.thread_url = reverse("approval_link_general_chat_thread", args=[self.link.token, self.bakery.pk])

    def test_a_link_visitor_writes_with_the_typed_name(self):
        response = self.client.post(self.post_url, {"body": "Aprovado na conversa", "typed_name": "Ana"},
                                    HTTP_USER_AGENT=UA)

        self.assertEqual(response.status_code, 302)
        message = ClientChatMessage.objects.get(body="Aprovado na conversa")
        self.assertEqual(message.typed_name, "Ana")
        self.assertEqual(message.approval_link, self.link)

    def test_a_link_message_needs_a_name(self):
        response = self.client.post(self.post_url, {"body": "Sem nome", "typed_name": ""}, HTTP_USER_AGENT=UA)

        self.assertEqual(response.status_code, 400)
        self.assertFalse(ClientChatMessage.objects.exists())

    def test_the_link_shows_the_thread_and_the_form(self):
        add_general_message(self.bakery, "Aviso do time", author=self.owner.user)

        response = self.client.get(reverse("approval_link_page", args=[self.link.token]), HTTP_USER_AGENT=UA)

        self.assertContains(response, "Aviso do time")
        self.assertContains(response, self.post_url)
        self.assertContains(response, self.thread_url)

    def test_the_link_thread_fragment_is_the_chat_only(self):
        add_general_message(self.bakery, "No fragmento", author=self.owner.user)

        response = self.client.get(self.thread_url, HTTP_USER_AGENT=UA)

        self.assertContains(response, "No fragmento")
        self.assertNotContains(response, "<html")

    def test_a_link_cannot_post_to_another_clients_chat(self):
        clinic = Client.objects.get(name="Clínica")
        url = reverse("approval_link_general_chat", args=[self.link.token, clinic.pk])

        response = self.client.post(url, {"body": "oi", "typed_name": "Ana"}, HTTP_USER_AGENT=UA)

        self.assertEqual(response.status_code, 404)
        self.assertFalse(ClientChatMessage.objects.exists())

    def test_a_revoked_link_reads_nothing(self):
        links.revoke_link(self.owner, self.bakery)

        self.assertEqual(self.client.get(self.thread_url, HTTP_USER_AGENT=UA).status_code, 404)


class GeneralChatNotificationTests(GeneralChatTestBase):
    def notified(self, username):
        return Notification.objects.filter(recipient__username=username, kind="general_chat_message")

    def test_a_client_message_notifies_the_account_manager_not_the_author(self):
        self.client.force_login(self.person.user)
        self.client.post(reverse("portal_general_comment", args=[self.bakery.pk]), {"body": "Olá"})

        self.assertEqual(self.notified(self.manager.user.username).count(), 1)
        self.assertFalse(self.notified(self.person.user.username).exists())
        self.assertEqual(self.notified(self.manager.user.username).first().url,
                         reverse("client_chat", args=[self.bakery.pk]))

    def test_a_team_message_notifies_the_client_people_with_a_login(self):
        self.client.force_login(self.owner.user)
        self.client.post(reverse("client_chat", args=[self.bakery.pk]), {"body": "Olá"})

        self.assertEqual(self.notified(self.person.user.username).count(), 1)
        self.assertEqual(self.notified(self.person.user.username).first().url, reverse("portal_list"))
        self.assertFalse(self.notified(self.manager.user.username).exists())

    def test_ten_messages_in_an_hour_send_one_chat_email_per_person(self):
        from django.core import mail

        with self.captureOnCommitCallbacks(execute=True):
            for index in range(10):
                add_general_message(self.bakery, f"Mensagem {index}", author=self.owner.user)

        sent = [m for m in mail.outbox if m.to == [self.person.user.email]]
        self.assertEqual(len(sent), 1)
        self.assertEqual(self.notified(self.person.user.username).count(), 10)
        self.assertTrue(self.notified(self.person.user.username).exclude(thread_key="").exists())
