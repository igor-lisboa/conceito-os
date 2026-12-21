"""Assignee notifications (NTF-004, NTF-012, NTF-013).

Everyone responsible for a post hears about its events, and about being added to it, as long as they can
open the post. Someone added to the post hears once; adding them again later sends nothing new.
"""

from apps.accounts.roles import Role
from apps.clients.models import ClientAccess
from apps.core.actors import actor_for
from apps.core.testing import make_membership
from apps.notifications.adapters import DjangoNotifier
from apps.notifications.models import Notification
from apps.portal.tests.test_review_page import ReviewTestBase
from apps.production.composition import build_content_service
from apps.production.domain.content import ContentFormat, VersionData
from apps.production.models import ContentItem
from apps.production.tests.post_data import PLANNED_FOR


class AssigneeNotificationTests(ReviewTestBase):
    def setUp(self):
        super().setUp()
        self.creative = make_membership(self.agency, Role.CREATIVE, username="criativa-padaria")
        ClientAccess.objects.create(organization=self.agency, client=self.bakery, membership=self.creative)
        self.outsider = make_membership(self.agency, Role.CREATIVE, username="criativa-fora")

    def new_piece(self, assignee_ids):
        content_id = build_content_service().create(
            actor_for(self.owner),
            client_id=self.bakery.pk,
            networks=["instagram"],
            assignee_ids=assignee_ids,
            planned_for=PLANNED_FOR,
            title="Post novo",
            content_format=ContentFormat.FEED.value,
            version=VersionData(caption="Legenda"),
        )
        return ContentItem.objects.get(pk=content_id)

    def recipients(self, kind):
        return set(Notification.objects.filter(kind=kind).values_list("recipient__username", flat=True))

    def test_a_creative_named_on_a_new_post_is_told_once(self):
        self.new_piece([self.owner.user_id, self.creative.user_id])

        self.assertEqual(self.recipients("piece_assigned"), {self.creative.user.username})
        note = Notification.objects.get(recipient=self.creative.user, kind="piece_assigned")
        self.assertIn("Post novo", note.message)

    def test_adding_someone_later_tells_them_and_re_adding_does_not_repeat(self):
        piece = self.new_piece([self.owner.user_id])
        service = build_content_service()

        both = [self.owner.user_id, self.creative.user_id]
        service.update_details(actor_for(self.owner), piece.pk, assignee_ids=both)
        service.update_details(actor_for(self.owner), piece.pk, assignee_ids=[self.owner.user_id])
        both = [self.owner.user_id, self.creative.user_id]
        service.update_details(actor_for(self.owner), piece.pk, assignee_ids=both)

        self.assertEqual(Notification.objects.filter(recipient=self.creative.user, kind="piece_assigned").count(), 1)

    def test_a_person_who_cannot_open_the_client_is_not_told_about_a_post_they_are_on(self):
        self.new_piece([self.owner.user_id, self.outsider.user_id])

        self.assertFalse(Notification.objects.filter(recipient=self.outsider.user).exists())

    def test_an_assignee_hears_about_a_client_approval_of_their_post(self):
        DjangoNotifier().notify(
            kind="approved_by_client",
            organization_id=self.agency.pk,
            client_id=self.bakery.pk,
            content_id=self.bakery_piece.pk,
            title="Pão de queijo",
            assignee_ids=[self.creative.user_id],
            actor_user_id=self.person.user_id,
            event_key="approved:test",
        )

        self.assertTrue(Notification.objects.filter(recipient=self.creative.user, kind="approved_by_client").exists())

    def test_an_assignee_who_cannot_open_the_client_hears_nothing_about_it(self):
        DjangoNotifier().notify(
            kind="approved_by_client",
            organization_id=self.agency.pk,
            client_id=self.bakery.pk,
            content_id=self.bakery_piece.pk,
            title="Pão de queijo",
            assignee_ids=[self.outsider.user_id],
            actor_user_id=self.person.user_id,
            event_key="approved:outsider",
        )

        self.assertFalse(Notification.objects.filter(recipient=self.outsider.user).exists())

    def test_the_actor_is_not_told_about_a_post_they_put_themselves_on(self):
        self.new_piece([self.owner.user_id])

        self.assertFalse(Notification.objects.filter(recipient=self.owner.user, kind="piece_assigned").exists())
