"""A chat message can be edited for one minute; deleting is soft and only the owner can look back (POR-024, D-168)."""

import datetime as dt

from django.urls import reverse
from django.utils import timezone

from apps.accounts.roles import Role
from apps.clients.models import ClientAccess
from apps.core.testing import make_membership
from apps.portal.general_chat import add_general_message
from apps.portal.models import ClientChatMessage
from apps.portal.tests.test_review_page import ReviewTestBase
from apps.production.comments import add_chat_message, add_comment
from apps.production.models import Comment


def age(message, seconds):
    type(message).all_objects.filter(pk=message.pk).update(
        created_at=timezone.now() - dt.timedelta(seconds=seconds)
    )


class EditWindowTests(ReviewTestBase):
    def test_a_general_message_older_than_a_minute_keeps_its_text(self):
        message = add_general_message(self.bakery, "Original", author=self.person.user)
        age(message, 61)
        self.client.force_login(self.person.user)

        response = self.client.post(
            reverse("portal_general_edit", args=[self.bakery.pk, message.pk]), {"body": "Tarde demais"}, follow=True
        )

        message.refresh_from_db()
        self.assertEqual(message.body, "Original")
        self.assertContains(response, "A message can only be edited for 1 minute after it is sent.")

    def test_a_post_message_older_than_a_minute_keeps_its_text_on_both_sides(self):
        for person, name in ((self.person, "portal_chat_edit"), (self.owner, "content_comment_edit")):
            message = add_chat_message(self.bakery_piece, "Original", author=person.user)
            age(message, 61)
            self.client.force_login(person.user)

            self.client.post(reverse(name, args=[self.bakery_piece.pk, message.pk]), {"body": "Tarde demais"})

            message.refresh_from_db()
            self.assertEqual(message.body, "Original")

    def test_the_edit_button_goes_away_after_a_minute_and_delete_stays(self):
        message = add_general_message(self.bakery, "Original", author=self.person.user)
        self.client.force_login(self.person.user)
        thread = reverse("portal_general_chat_thread", args=[self.bakery.pk])
        edit = reverse("portal_general_edit", args=[self.bakery.pk, message.pk])
        delete = reverse("portal_general_delete", args=[self.bakery.pk, message.pk])
        self.assertContains(self.client.get(thread), edit)

        age(message, 61)

        response = self.client.get(thread)
        self.assertNotContains(response, edit)
        self.assertContains(response, delete)

    def test_an_internal_note_has_no_time_limit(self):
        note = add_comment(self.bakery_piece, self.owner.user, "nota")
        age(note, 3600)
        self.client.force_login(self.owner.user)

        self.client.post(
            reverse("content_comment_edit", args=[self.bakery_piece.pk, note.pk]), {"body": "nota corrigida"}
        )

        note.refresh_from_db()
        self.assertEqual(note.body, "nota corrigida")


class DeletedMessagesTests(ReviewTestBase):
    def setUp(self):
        super().setUp()
        self.manager = make_membership(self.agency, Role.ACCOUNT_MANAGER, username="gestora")
        ClientAccess.objects.create(organization=self.agency, client=self.bakery, membership=self.manager)
        add_general_message(self.bakery, "Mensagem apagada", author=self.person.user).delete()
        add_chat_message(self.bakery_piece, "Post apagado", author=self.person.user).delete()

    def test_the_row_is_kept(self):
        self.assertFalse(ClientChatMessage.objects.exists())
        self.assertTrue(ClientChatMessage.all_objects.filter(body="Mensagem apagada").exists())
        self.assertTrue(Comment.all_objects.filter(body="Post apagado").exists())

    def test_the_owner_sees_deleted_messages_only_after_asking(self):
        self.client.force_login(self.owner.user)
        url = reverse("client_chat", args=[self.bakery.pk])

        first = self.client.get(url)
        self.assertNotContains(first, "Mensagem apagada")
        self.assertContains(first, "Show deleted messages")
        self.assertContains(self.client.get(url + "?deleted=1"), "Mensagem apagada")
        thread = reverse("content_chat_thread", args=[self.bakery_piece.pk])
        self.assertNotContains(self.client.get(thread), "Post apagado")
        self.assertContains(self.client.get(thread + "?deleted=1"), "Post apagado")

    def test_nobody_else_sees_them_even_by_asking(self):
        for person, urls in (
            (self.manager, [reverse("client_chat", args=[self.bakery.pk]),
                            reverse("client_chat_thread", args=[self.bakery.pk]),
                            reverse("content_chat_thread", args=[self.bakery_piece.pk])]),
            (self.person, [reverse("portal_general_chat_thread", args=[self.bakery.pk]),
                           reverse("portal_chat_thread", args=[self.bakery_piece.pk]),
                           reverse("portal_list")]),
        ):
            self.client.force_login(person.user)
            for url in urls:
                response = self.client.get(url + "?deleted=1")
                self.assertEqual(response.status_code, 200)
                self.assertNotContains(response, "apagad")
                self.assertNotContains(response, "Show deleted messages")
