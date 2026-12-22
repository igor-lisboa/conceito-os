"""A link visitor edits and deletes only the messages their own browser wrote through the link (DLV-044, D-118).

The session remembers the messages it posted. Another browser, a team message or another client's message is
"not found" for the link (SEC-017, POR-025).
"""

from django.test import Client as BrowserClient
from django.urls import reverse

from apps.portal import links
from apps.portal.models import ClientChatMessage
from apps.portal.tests.test_review_page import ReviewTestBase
from apps.production.comments import add_chat_message
from apps.production.models import Comment

UA = "Mozilla/5.0 (own message test)"


class LinkVisitorOwnMessagesTests(ReviewTestBase):
    def setUp(self):
        super().setUp()
        self.link = links.create_link(self.owner, self.bakery)
        self.post_url = reverse("approval_link_chat", args=[self.link.token, self.bakery_piece.pk])
        self.thread_url = reverse("approval_link_chat_thread", args=[self.link.token, self.bakery_piece.pk])
        self.other_browser = BrowserClient()

    def write_post_message(self, body="Ótimo!", browser=None):
        (browser or self.client).post(self.post_url, {"body": body, "typed_name": "Maria"}, HTTP_USER_AGENT=UA)
        return Comment.objects.get(body=body)

    def edit_url(self, comment):
        return reverse("approval_link_comment_edit", args=[self.link.token, comment.pk])

    def delete_url(self, comment):
        return reverse("approval_link_comment_delete", args=[self.link.token, comment.pk])

    def test_the_visitor_edits_their_own_message_through_the_link(self):
        comment = self.write_post_message()

        response = self.client.post(self.edit_url(comment), {"body": "Mudei de ideia"}, HTTP_USER_AGENT=UA)

        self.assertEqual(response.status_code, 302)
        comment.refresh_from_db()
        self.assertEqual(comment.body, "Mudei de ideia")
        self.assertIsNotNone(comment.edited_at)

    def test_the_visitor_deletes_their_own_message_through_the_link(self):
        comment = self.write_post_message()

        response = self.client.post(self.delete_url(comment), HTTP_USER_AGENT=UA)

        self.assertEqual(response.status_code, 302)
        self.assertFalse(Comment.objects.filter(pk=comment.pk).exists())

    def test_another_browser_cannot_edit_or_delete_the_message(self):
        comment = self.write_post_message()

        edit = self.other_browser.post(self.edit_url(comment), {"body": "invadido"}, HTTP_USER_AGENT=UA)
        delete = self.other_browser.post(self.delete_url(comment), HTTP_USER_AGENT=UA)

        self.assertEqual(edit.status_code, 404)
        self.assertEqual(delete.status_code, 404)
        comment.refresh_from_db()
        self.assertEqual(comment.body, "Ótimo!")

    def test_a_team_message_cannot_be_changed_through_the_link(self):
        team_comment = add_chat_message(self.bakery_piece, "Já ajustamos", author=self.owner.user)

        response = self.client.post(self.edit_url(team_comment), {"body": "trocado"}, HTTP_USER_AGENT=UA)

        self.assertEqual(response.status_code, 404)
        team_comment.refresh_from_db()
        self.assertEqual(team_comment.body, "Já ajustamos")

    def test_an_empty_edit_is_refused_and_the_message_is_kept(self):
        comment = self.write_post_message()

        self.client.post(self.edit_url(comment), {"body": "   "}, HTTP_USER_AGENT=UA)

        comment.refresh_from_db()
        self.assertEqual(comment.body, "Ótimo!")

    def test_the_thread_shows_edit_controls_only_to_the_browser_that_wrote_the_message(self):
        comment = self.write_post_message()

        own = self.client.get(self.thread_url, HTTP_USER_AGENT=UA)
        other = self.other_browser.get(self.thread_url, HTTP_USER_AGENT=UA)

        self.assertContains(own, self.edit_url(comment))
        self.assertContains(own, self.delete_url(comment))
        self.assertContains(other, "Ótimo!")
        self.assertNotContains(other, self.edit_url(comment))

    def test_the_review_page_shows_the_controls_to_the_writer_only(self):
        comment = self.write_post_message()
        review_url = reverse("approval_link_page", args=[self.link.token])

        own = self.client.get(review_url, HTTP_USER_AGENT=UA)
        other = self.other_browser.get(review_url, HTTP_USER_AGENT=UA)

        self.assertContains(own, self.edit_url(comment))
        self.assertNotContains(other, self.edit_url(comment))

    def test_an_invalid_link_refuses_the_change(self):
        comment = self.write_post_message()
        links.revoke_link(self.owner, self.bakery)

        response = self.client.post(self.edit_url(comment), {"body": "depois"}, HTTP_USER_AGENT=UA)

        self.assertEqual(response.status_code, 404)
        comment.refresh_from_db()
        self.assertEqual(comment.body, "Ótimo!")


class LinkVisitorGeneralChatOwnMessagesTests(ReviewTestBase):
    def setUp(self):
        super().setUp()
        self.link = links.create_link(self.owner, self.bakery)
        self.general_url = reverse("approval_link_general_chat", args=[self.link.token, self.bakery.pk])
        self.other_browser = BrowserClient()

    def write_general_message(self, body="Bom dia", browser=None):
        (browser or self.client).post(self.general_url, {"body": body, "typed_name": "Maria"}, HTTP_USER_AGENT=UA)
        return ClientChatMessage.objects.get(body=body)

    def test_the_visitor_edits_and_deletes_their_own_general_message(self):
        message = self.write_general_message()
        edit = reverse("approval_link_general_edit", args=[self.link.token, message.pk])
        delete = reverse("approval_link_general_delete", args=[self.link.token, message.pk])

        self.client.post(edit, {"body": "Boa tarde"}, HTTP_USER_AGENT=UA)
        message.refresh_from_db()
        self.assertEqual(message.body, "Boa tarde")

        self.client.post(delete, HTTP_USER_AGENT=UA)
        self.assertFalse(ClientChatMessage.objects.filter(pk=message.pk).exists())

    def test_another_browser_cannot_change_a_general_message(self):
        message = self.write_general_message()
        edit = reverse("approval_link_general_edit", args=[self.link.token, message.pk])

        response = self.other_browser.post(edit, {"body": "invadido"}, HTTP_USER_AGENT=UA)

        self.assertEqual(response.status_code, 404)
        message.refresh_from_db()
        self.assertEqual(message.body, "Bom dia")
