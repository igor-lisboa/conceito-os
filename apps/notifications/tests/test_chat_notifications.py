"""Post-chat notifications (NTF-004, NTF-014, NTF-015; G-11).

A client person's message notifies the post's assignees and the client's account managers; a team member's
message notifies the client people with access to the brand. The author is never notified, a link message
notifies nobody, and chat email goes out at most once per chat per person per hour.
"""

from datetime import timedelta

from django.core import mail
from django.urls import reverse
from django.utils import timezone

from apps.clients.models import ClientAccess
from apps.notifications.models import Notification
from apps.portal.tests.test_review_page import ReviewTestBase
from apps.production.comments import add_chat_message


class ChatNotificationTests(ReviewTestBase):
    def setUp(self):
        super().setUp()
        self.piece = self.bakery_piece
        self.piece.assignees.add(self.owner.user)
        self.manager = self.clinic_manager()

    def clinic_manager(self):
        from apps.accounts.roles import Role
        from apps.core.testing import make_membership

        manager = make_membership(self.agency, Role.ACCOUNT_MANAGER, username="gestora-padaria")
        ClientAccess.objects.create(organization=self.agency, client=self.bakery, membership=manager)
        return manager

    def chat(self, author, body="Mensagem"):
        with self.captureOnCommitCallbacks(execute=True):
            return add_chat_message(self.piece, body, author=author.user)

    def recipients(self):
        return set(Notification.objects.filter(kind="chat_message").values_list("recipient__username", flat=True))

    def test_a_client_message_notifies_the_assignee_and_the_account_manager_not_the_author(self):
        self.chat(self.person)

        self.assertEqual(self.recipients(), {self.owner.user.username, self.manager.user.username})
        note = Notification.objects.get(recipient=self.owner.user, kind="chat_message")
        self.assertEqual(note.url, reverse("content_detail", args=[self.piece.pk]))
        self.assertIn(self.person.user.get_full_name() or self.person.user.email, note.message)

    def test_a_team_message_notifies_the_client_people_on_the_portal(self):
        self.chat(self.owner)

        self.assertEqual(self.recipients(), {self.person.user.username})
        note = Notification.objects.get(recipient=self.person.user, kind="chat_message")
        self.assertEqual(note.url, reverse("portal_detail", args=[self.piece.pk]))

    # NTF-009
    def test_a_message_from_another_client_is_never_sent_to_this_client(self):
        from apps.accounts.roles import Role
        from apps.core.testing import make_membership

        outsider = make_membership(self.agency, Role.CLIENT, username="cliente-clinica")
        ClientAccess.objects.create(organization=self.agency, client=self.clinic, membership=outsider)

        self.chat(self.owner)

        self.assertFalse(Notification.objects.filter(recipient=outsider.user, kind="chat_message").exists())

    def test_a_link_message_notifies_nobody(self):
        add_chat_message(self.piece, "Aprovado pelo link", typed_name="Ana")

        self.assertFalse(Notification.objects.filter(kind="chat_message").exists())

    def test_the_team_member_who_wrote_is_not_notified_of_their_own_message(self):
        self.chat(self.owner)

        self.assertFalse(Notification.objects.filter(recipient=self.owner.user, kind="chat_message").exists())

    def test_ten_client_messages_in_an_hour_give_ten_notifications_and_one_email_each(self):
        for index in range(10):
            self.chat(self.person, body=f"Mensagem {index}")

        self.assertEqual(Notification.objects.filter(recipient=self.owner.user, kind="chat_message").count(), 10)
        sent = [m for m in mail.outbox if m.to in ([self.owner.user.email], [self.manager.user.email])]
        self.assertEqual(len(sent), 2)

    def test_chat_email_comes_again_after_the_hour(self):
        self.chat(self.person, body="Primeira")
        Notification.objects.filter(emailed_at__isnull=False).update(emailed_at=timezone.now() - timedelta(hours=2))
        mail.outbox.clear()

        self.chat(self.person, body="Depois de uma hora")

        self.assertEqual(len([m for m in mail.outbox if m.to == [self.owner.user.email]]), 1)

    # POR-005
    def test_a_person_who_turned_chat_email_off_gets_the_notification_but_no_email(self):
        from apps.notifications.models import NotificationPreference

        NotificationPreference.objects.create(user=self.owner.user, kind="chat_message", email_enabled=False)

        self.chat(self.person)

        self.assertTrue(Notification.objects.filter(recipient=self.owner.user, kind="chat_message").exists())
        self.assertFalse([m for m in mail.outbox if m.to == [self.owner.user.email]])
