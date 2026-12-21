"""The author edits or deletes their own chat message (DLV-044, DLV-045; POR-024).

Only the author may change a message, on both the post chat and the general chat. Others get 403, another client's
message is "not found" (404). A deleted message leaves the thread. The controls show only to the author.
"""

from django.urls import reverse

from apps.accounts.roles import Role
from apps.clients.models import ClientAccess
from apps.core.testing import make_membership
from apps.portal.general_chat import add_general_message
from apps.portal.models import ClientChatMessage
from apps.portal.tests.test_review_page import ReviewTestBase
from apps.production.comments import add_chat_message, add_comment
from apps.production.models import Comment, CommentKind


class ChatEditDeleteTests(ReviewTestBase):
    def setUp(self):
        super().setUp()
        self.other = make_membership(self.agency, Role.CLIENT, username="outra-pessoa-padaria")
        ClientAccess.objects.create(organization=self.agency, client=self.bakery, membership=self.other)
        self.manager = make_membership(self.agency, Role.ACCOUNT_MANAGER, username="gestora-padaria")
        ClientAccess.objects.create(organization=self.agency, client=self.bakery, membership=self.manager)

    def general_url(self, name, message, client=None):
        return reverse(name, args=[(client or self.bakery).pk, message.pk])

    def test_the_author_edits_their_general_message_and_it_is_marked_edited(self):
        message = add_general_message(self.bakery, "Primeira versão", author=self.person.user)
        self.client.force_login(self.person.user)

        response = self.client.post(self.general_url("portal_general_edit", message), {"body": "Versão corrigida"})

        self.assertEqual(response.status_code, 302)
        message.refresh_from_db()
        self.assertEqual(message.body, "Versão corrigida")
        self.assertIsNotNone(message.edited_at)
        self.assertContains(self.client.get(reverse("portal_list")), "edited")

    def test_another_person_cannot_edit_someone_elses_general_message(self):
        message = add_general_message(self.bakery, "Da Ana", author=self.person.user)
        self.client.force_login(self.other.user)

        response = self.client.post(self.general_url("portal_general_edit", message), {"body": "Trocado"})

        self.assertEqual(response.status_code, 403)
        message.refresh_from_db()
        self.assertEqual(message.body, "Da Ana")

    def test_the_author_deletes_their_general_message_and_it_leaves_the_thread(self):
        message = add_general_message(self.bakery, "Para apagar", author=self.person.user)
        self.client.force_login(self.person.user)

        self.client.post(self.general_url("portal_general_delete", message))

        self.assertNotContains(self.client.get(reverse("portal_general_chat_thread", args=[self.bakery.pk])),
                               "Para apagar")
        self.assertFalse(ClientChatMessage.objects.filter(pk=message.pk).exists())
        self.assertTrue(ClientChatMessage.all_objects.filter(pk=message.pk).exists())

    def test_the_team_author_edits_and_deletes_on_the_team_chat_page(self):
        message = add_general_message(self.bakery, "Do time", author=self.owner.user)
        self.client.force_login(self.owner.user)

        self.client.post(self.general_url("client_chat_edit", message), {"body": "Do time, corrigido"})
        message.refresh_from_db()
        self.assertEqual(message.body, "Do time, corrigido")

        self.client.post(self.general_url("client_chat_delete", message))
        self.assertFalse(ClientChatMessage.objects.filter(pk=message.pk).exists())

    def test_a_client_person_cannot_use_the_team_edit_route(self):
        message = add_general_message(self.bakery, "Do time", author=self.owner.user)
        self.client.force_login(self.person.user)

        self.assertEqual(self.client.post(self.general_url("client_chat_edit", message), {"body": "x"}).status_code,
                         403)

    def test_another_clients_message_is_not_found(self):
        clinic = self.clinic
        message = add_general_message(clinic, "Da clínica", author=self.owner.user)
        self.client.force_login(self.person.user)

        response = self.client.post(
            reverse("portal_general_edit", args=[self.bakery.pk, message.pk]), {"body": "x"}
        )

        self.assertEqual(response.status_code, 404)

    def test_the_author_edits_their_post_chat_message_on_the_portal(self):
        comment = add_chat_message(self.bakery_piece, "Texto antigo", author=self.person.user)
        self.client.force_login(self.person.user)

        self.client.post(reverse("portal_chat_edit", args=[self.bakery_piece.pk, comment.pk]),
                         {"body": "Texto novo"})

        comment.refresh_from_db()
        self.assertEqual(comment.body, "Texto novo")
        self.assertIsNotNone(comment.edited_at)

    def test_another_person_cannot_edit_or_delete_a_post_chat_message(self):
        comment = add_chat_message(self.bakery_piece, "Da Ana", author=self.person.user)
        self.client.force_login(self.other.user)

        edit = self.client.post(reverse("portal_chat_edit", args=[self.bakery_piece.pk, comment.pk]), {"body": "x"})
        delete = self.client.post(reverse("portal_chat_delete", args=[self.bakery_piece.pk, comment.pk]))

        self.assertEqual(edit.status_code, 403)
        self.assertEqual(delete.status_code, 403)
        self.assertTrue(Comment.objects.filter(pk=comment.pk).exists())

    def test_the_author_deletes_their_post_chat_message(self):
        comment = add_chat_message(self.bakery_piece, "Para apagar", author=self.person.user)
        self.client.force_login(self.person.user)

        self.client.post(reverse("portal_chat_delete", args=[self.bakery_piece.pk, comment.pk]))

        self.assertFalse(Comment.objects.filter(pk=comment.pk).exists())

    def test_an_internal_note_cannot_be_edited_from_the_portal(self):
        note = add_comment(self.bakery_piece, self.person.user, "nota-interna")
        self.client.force_login(self.person.user)

        response = self.client.post(reverse("portal_chat_edit", args=[self.bakery_piece.pk, note.pk]), {"body": "x"})

        self.assertEqual(response.status_code, 404)
        self.assertEqual(note.kind, CommentKind.NOTE)

    def test_the_controls_show_only_to_the_author(self):
        add_general_message(self.bakery, "Da Ana", author=self.person.user)
        self.client.force_login(self.person.user)
        self.assertContains(self.client.get(reverse("portal_general_chat_thread", args=[self.bakery.pk])),
                            "Edit or delete")
        self.client.force_login(self.other.user)
        self.assertNotContains(self.client.get(reverse("portal_general_chat_thread", args=[self.bakery.pk])),
                               "Edit or delete")
