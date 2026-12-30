"""The post chat (DLV-044, DLV-046; D-63, D-64; POR-024 to POR-026, POR-014, POR-016, G-11, G-12).

The team, the signed-in client and a link visitor share one chat per post. Internal notes never reach the portal
or the link. Chat fragments refresh by polling; the interval comes from REALTIME_POLL_SECONDS.
"""

from importlib import import_module

from django.apps import apps as django_apps
from django.test import override_settings
from django.urls import reverse

from apps.portal import links
from apps.portal.tests.test_review_page import ReviewTestBase
from apps.production.comments import add_chat_message
from apps.production.domain.states import ContentState
from apps.production.models import Comment, CommentKind

UA = "Mozilla/5.0 (chat test)"


class TeamAndPortalChatTests(ReviewTestBase):
    def setUp(self):
        super().setUp()
        self.person_url = reverse("portal_comment", args=[self.bakery_piece.pk])
        self.team_url = reverse("content_chat", args=[self.bakery_piece.pk])

    def test_a_client_message_is_seen_by_the_team_on_the_feedbacks_tab(self):
        self.client.force_login(self.person.user)
        response = self.client.post(self.person_url, {"body": "Gostei da cor", "next": ""})
        self.assertEqual(response.status_code, 302)

        self.client.force_login(self.owner.user)
        feedbacks = self.client.get(reverse("content_edit", args=[self.bakery_piece.pk]), {"tab": "feedbacks"})
        self.assertContains(feedbacks, "Gostei da cor")
        self.assertEqual(Comment.objects.get(body="Gostei da cor").kind, CommentKind.CHAT)

    def test_a_team_message_is_seen_by_the_client_on_the_portal_post(self):
        self.client.force_login(self.owner.user)
        self.client.post(self.team_url, {"body": "Já ajustamos o texto"})

        self.client.force_login(self.person.user)
        response = self.client.get(reverse("portal_detail", args=[self.bakery_piece.pk]))
        self.assertContains(response, "Já ajustamos o texto")

    def test_an_internal_note_never_reaches_the_portal_or_its_thread(self):
        self.client.force_login(self.owner.user)
        self.client.post(reverse("content_comment", args=[self.bakery_piece.pk]), {"body": "segredo-da-equipe"})
        self.assertEqual(Comment.objects.get(body="segredo-da-equipe").kind, CommentKind.NOTE)

        self.client.force_login(self.person.user)
        detail = self.client.get(reverse("portal_detail", args=[self.bakery_piece.pk]))
        thread = self.client.get(reverse("portal_chat_thread", args=[self.bakery_piece.pk]))
        review = self.client.get(reverse("portal_list"))
        for response in (detail, thread, review):
            self.assertNotContains(response, "segredo-da-equipe")

    def test_the_team_status_tab_keeps_the_note_and_the_feedbacks_tab_does_not(self):
        self.client.force_login(self.owner.user)
        self.client.post(reverse("content_comment", args=[self.bakery_piece.pk]), {"body": "nota-so-da-equipe"})
        status = self.client.get(reverse("content_edit", args=[self.bakery_piece.pk]), {"tab": "status"})
        feedbacks = self.client.get(reverse("content_edit", args=[self.bakery_piece.pk]), {"tab": "feedbacks"})
        self.assertContains(status, "nota-so-da-equipe")
        self.assertNotContains(feedbacks, "nota-so-da-equipe")

    def test_the_portal_thread_fragment_is_the_chat_only(self):
        add_chat_message(self.bakery_piece, "mensagem-do-chat", author=self.owner.user)
        self.client.force_login(self.person.user)
        response = self.client.get(reverse("portal_chat_thread", args=[self.bakery_piece.pk]))
        self.assertContains(response, "mensagem-do-chat")
        self.assertNotContains(response, "<html", status_code=200)

    def test_another_clients_post_chat_is_not_found(self):
        self.client.force_login(self.person.user)
        other = self.clinic_piece.pk
        self.assertEqual(self.client.get(reverse("portal_chat_thread", args=[other])).status_code, 404)
        self.assertEqual(self.client.post(reverse("portal_comment", args=[other]), {"body": "oi"}).status_code, 404)
        self.assertFalse(Comment.objects.filter(content=self.clinic_piece, kind=CommentKind.CHAT).exists())

    def test_the_client_cannot_post_to_the_team_chat(self):
        self.client.force_login(self.person.user)
        response = self.client.post(self.team_url, {"body": "não deveria entrar"})
        self.assertEqual(response.status_code, 403)
        self.assertFalse(Comment.objects.filter(body="não deveria entrar").exists())

    def test_a_request_for_changes_puts_its_message_in_the_chat(self):
        self.client.force_login(self.person.user)
        response = self.client.post(
            reverse("portal_review_decision", args=[self.bakery_piece.pk]),
            {"decision": "request_changes", "comment": "Trocar a foto da capa"},
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.state_of(self.bakery_piece), ContentState.CHANGES_REQUESTED.value)
        thread = self.client.get(reverse("portal_chat_thread", args=[self.bakery_piece.pk]))
        self.assertContains(thread, "Trocar a foto da capa")

    def test_an_approval_puts_no_message_in_the_chat(self):
        self.client.force_login(self.person.user)
        self.client.post(
            reverse("portal_review_decision", args=[self.bakery_piece.pk]),
            {"decision": "approve", "comment": "obs-que-nao-vai-ao-chat"},
        )
        self.assertFalse(Comment.objects.filter(body="obs-que-nao-vai-ao-chat").exists())


class LinkChatTests(ReviewTestBase):
    def setUp(self):
        super().setUp()
        self.link = links.create_link(self.owner, self.bakery)
        self.post_url = reverse("approval_link_chat", args=[self.link.token, self.bakery_piece.pk])
        self.thread_url = reverse("approval_link_chat_thread", args=[self.link.token, self.bakery_piece.pk])

    def test_a_link_message_needs_the_typed_name(self):
        response = self.client.post(self.post_url, {"body": "Ótimo!", "typed_name": "  "}, HTTP_USER_AGENT=UA)
        self.assertEqual(response.status_code, 400)
        self.assertContains(response, "Type your name to send a message.", status_code=400)
        self.assertFalse(Comment.objects.filter(body="Ótimo!").exists())

    def test_a_link_message_keeps_the_name_and_the_link_and_has_no_account(self):
        response = self.client.post(self.post_url, {"body": "Pode publicar", "typed_name": "Ana Lima"},
                                    HTTP_USER_AGENT=UA)
        self.assertEqual(response.status_code, 302)
        comment = Comment.objects.get(body="Pode publicar")
        self.assertEqual(comment.kind, CommentKind.CHAT)
        self.assertIsNone(comment.author_id)
        self.assertEqual(comment.typed_name, "Ana Lima")
        self.assertEqual(comment.approval_link_id, self.link.pk)

    def test_the_link_thread_shows_the_message_with_the_via_link_label(self):
        self.client.post(self.post_url, {"body": "Tudo certo", "typed_name": "Ana Lima"})
        response = self.client.get(self.thread_url, HTTP_USER_AGENT=UA)
        self.assertContains(response, "Tudo certo")
        self.assertContains(response, "Ana Lima")
        self.assertContains(response, "via link")

    def test_a_link_cannot_post_on_another_clients_post(self):
        other = reverse("approval_link_chat", args=[self.link.token, self.clinic_piece.pk])
        response = self.client.post(other, {"body": "oi", "typed_name": "Ana"})
        self.assertEqual(response.status_code, 400)
        self.assertContains(response, "This post is not available.", status_code=400)
        self.assertFalse(Comment.objects.filter(body="oi").exists())

    def test_the_link_thread_is_refused_until_the_client_allows_approval_without_login(self):
        self.bakery.approval_without_login = False
        self.bakery.save(update_fields=["approval_without_login"])
        add_chat_message(self.bakery_piece, "dentro-do-chat", author=self.owner.user)
        response = self.client.get(self.thread_url, HTTP_USER_AGENT=UA)
        self.assertEqual(response.status_code, 403)
        self.assertNotContains(response, "dentro-do-chat", status_code=403)

    def test_a_revoked_link_gets_no_thread(self):
        links.revoke_link(self.owner, self.bakery)
        response = self.client.get(self.thread_url, HTTP_USER_AGENT=UA)
        self.assertEqual(response.status_code, 404)

    def test_a_link_request_for_changes_puts_its_message_in_the_chat(self):
        response = self.client.post(
            reverse("approval_link_decide", args=[self.link.token, self.bakery_piece.pk]),
            {"decision": "request_changes", "comment": "Mudar o título", "typed_name": "Ana Lima"},
            HTTP_USER_AGENT=UA,
        )
        self.assertEqual(response.status_code, 302)
        comment = Comment.objects.get(body="Mudar o título")
        self.assertEqual(comment.kind, CommentKind.CHAT)
        self.assertEqual(comment.typed_name, "Ana Lima")


class PollingTests(ReviewTestBase):
    def test_the_pages_carry_the_refresh_interval_and_the_script(self):
        self.client.force_login(self.person.user)
        response = self.client.get(reverse("portal_list"))
        self.assertContains(response, 'data-poll-seconds="5"')
        self.assertContains(response, "js/thread-poll.js")
        self.assertContains(response, "data-poll-url=")

    @override_settings(REALTIME_POLL_SECONDS=0)
    # ARC-017, ARC-020
    def test_zero_turns_the_polling_off(self):
        self.client.force_login(self.person.user)
        response = self.client.get(reverse("portal_list"))
        self.assertContains(response, 'data-poll-seconds="0"')

    def test_the_default_interval_is_five_seconds(self):
        from django.conf import settings
        self.assertEqual(settings.REALTIME_POLL_SECONDS, 5)


class BackfillTests(ReviewTestBase):
    def test_client_comments_become_chat_and_team_comments_stay_notes(self):
        Comment.objects.create(organization=self.agency, content=self.bakery_piece, author=self.person.user,
                               body="comentário da cliente")
        Comment.objects.create(organization=self.agency, content=self.bakery_piece, author=self.owner.user,
                               body="comentário da equipe")
        migration = import_module("apps.production.migrations.0015_comment_kind_and_link")
        migration.mark_client_comments_as_chat(django_apps, None)
        self.assertEqual(Comment.objects.get(body="comentário da cliente").kind, CommentKind.CHAT)
        self.assertEqual(Comment.objects.get(body="comentário da equipe").kind, CommentKind.NOTE)
