"""How a client decision was given is named in its notification (NTF-016; D-55, D-61, G-03).

A portal decision uses the plain message. A decision recorded by hand names the team member who recorded it,
and a decision through the approval link names the typed name. The kinds stay the same as for a portal decision.
"""

from apps.accounts.roles import Role
from apps.clients.models import ClientAccess
from apps.core.actors import actor_for
from apps.core.testing import make_membership
from apps.notifications.models import Notification
from apps.portal.tests.test_review_page import ReviewTestBase
from apps.production.composition import build_content_service


# NTF-002: a decision notice says what happened, which client and who. The link to the item is checked
# in test_chat_notifications.py.
class DecisionNotificationTests(ReviewTestBase):
    def setUp(self):
        super().setUp()
        self.manager = make_membership(self.agency, Role.ACCOUNT_MANAGER, username="gestora-padaria")
        ClientAccess.objects.create(organization=self.agency, client=self.bakery, membership=self.manager)
        self.service = build_content_service()

    def approved_note(self, username):
        return Notification.objects.get(recipient__username=username, kind="approved_by_client")

    def test_a_portal_decision_has_the_plain_message(self):
        self.service.decide_client(actor_for(self.person), self.bakery_piece.pk, approve=True)

        note = self.approved_note(self.owner.user.username)
        self.assertEqual(note.message, "Padaria approved “Pão de queijo”.")

    def test_a_decision_recorded_by_hand_names_the_team_member(self):
        self.service.record_manual_approval(
            actor_for(self.owner), self.bakery_piece.pk, approver_ids=[self.person.user_id], reason="WhatsApp"
        )

        note = self.approved_note(self.manager.user.username)
        self.assertEqual(note.kind, "approved_by_client")
        self.assertIn("Recorded by", note.message)
        owner_name = self.owner.user.get_full_name() or self.owner.user.email
        self.assertTrue(note.message.endswith(f"by {owner_name}, manual."))

    def test_the_recorder_is_not_told_about_their_own_recording(self):
        self.service.record_manual_approval(
            actor_for(self.owner), self.bakery_piece.pk, approver_ids=[self.person.user_id], reason="WhatsApp"
        )

        self.assertFalse(Notification.objects.filter(recipient=self.owner.user, kind="approved_by_client").exists())

    def test_a_decision_through_the_link_names_the_typed_name(self):
        self.service.decide_client(
            actor_for(self.person),
            self.bakery_piece.pk,
            approve=False,
            comment="Trocar a cor",
            evidence={"typed_name": "Ana Souza"},
        )

        note = Notification.objects.get(recipient__username=self.owner.user.username, kind="changes_requested")
        self.assertTrue(note.message.endswith("Ana Souza, via approval link."))
