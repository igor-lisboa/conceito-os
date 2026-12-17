"""Changes after client approval need a confirmation, and the confirmed change removes the approval
(PRO-024). Undo publish (PRO-025). Scheduled and published pieces keep their planned date locked."""

from datetime import datetime

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.clients.models import Client
from apps.core.actors import actor_for
from apps.core.exceptions import DomainError
from apps.core.testing import add_client_contact, make_organization, make_owner
from apps.production.composition import build_content_service
from apps.production.domain.content import (
    ApprovalDecision,
    ApprovalStage,
    ConfirmationRequired,
    ContentFormat,
    VersionData,
)
from apps.production.domain.states import ContentState
from apps.production.forms import with_client_approval
from apps.production.models import Approval, ContentItem
from apps.production.tests.post_data import PLANNED_FOR

PLANNED = timezone.make_aware(datetime(2030, 3, 10, 9, 0))
MOVED = timezone.make_aware(datetime(2030, 3, 12, 14, 30))
SCHEDULED_FOR = timezone.make_aware(datetime(2030, 3, 20, 10, 0))


class ApprovalConfirmationTests(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.client_record = Client.objects.create(
            organization=self.agency, name="Padaria", client_approval_required=True
        )
        self.contact = add_client_contact(self.agency, self.client_record)
        self.service = build_content_service()
        self.piece_id = self.service.create(
            actor_for(self.owner),
            client_id=self.client_record.pk,
            networks=["instagram"],
            assignee_ids=[self.owner.user_id],
            planned_for=PLANNED_FOR,
            title="Post",
            content_format=ContentFormat.FEED.value,
            version=VersionData(caption="Legenda"),
        )
        self.service.reschedule(actor_for(self.owner), self.piece_id, when=PLANNED, reason="Primeira data")

    def owner_actor(self):
        return actor_for(self.owner)

    def client_actor(self):
        return actor_for(self.contact)

    def item(self):
        return ContentItem.objects.get(pk=self.piece_id)

    def client_approved(self):
        return with_client_approval(ContentItem.objects.filter(pk=self.piece_id)).get().client_approved

    def send_to_internal_review(self):
        actor = self.owner_actor()
        self.service.move_to(actor, self.piece_id, ContentState.PLANNED)
        self.service.move_to(actor, self.piece_id, ContentState.IN_PRODUCTION)
        self.service.move_to(actor, self.piece_id, ContentState.INTERNAL_REVIEW)

    def client_approve(self):
        self.send_to_internal_review()
        self.service.decide_internal(self.owner_actor(), self.piece_id, approve=True)
        self.service.decide_client(self.client_actor(), self.piece_id, approve=True)
        self.assertEqual(self.item().state, ContentState.APPROVED.value)
        self.assertTrue(self.client_approved())

    def publish(self):
        self.client_approve()
        self.service.schedule(self.owner_actor(), self.piece_id, when=SCHEDULED_FOR)
        self.service.mark_published(self.owner_actor(), self.piece_id, url="https://example.com/post")
        self.assertEqual(self.item().state, ContentState.PUBLISHED.value)

    # --- planned date ------------------------------------------------------

    def test_a_change_after_client_approval_asks_for_confirmation_and_changes_nothing(self):
        self.client_approve()

        with self.assertRaises(ConfirmationRequired):
            self.service.reschedule(self.owner_actor(), self.piece_id, when=MOVED, reason="Mudança")

        self.assertEqual(self.item().planned_for, PLANNED)
        self.assertEqual(self.item().state, ContentState.APPROVED.value)
        self.assertTrue(self.client_approved())

    def test_a_confirmed_change_removes_the_client_approval_and_goes_back_to_internal_review(self):
        self.client_approve()

        self.service.reschedule(self.owner_actor(), self.piece_id, when=MOVED, reason="Mudança", confirmed=True)

        self.assertEqual(self.item().planned_for, MOVED)
        self.assertEqual(self.item().state, ContentState.INTERNAL_REVIEW.value)
        self.assertFalse(self.client_approved())
        self.assertTrue(
            Approval.objects.filter(content_id=self.piece_id, decision=ApprovalDecision.APPROVAL_REMOVED.value).exists()
        )

    def test_after_a_confirmed_change_the_client_must_approve_again(self):
        self.client_approve()
        self.service.reschedule(self.owner_actor(), self.piece_id, when=MOVED, reason="Mudança", confirmed=True)

        self.service.decide_internal(self.owner_actor(), self.piece_id, approve=True)
        self.assertEqual(self.item().state, ContentState.CLIENT_REVIEW.value)
        self.assertFalse(self.client_approved())

        self.service.decide_client(self.client_actor(), self.piece_id, approve=True)
        self.assertEqual(self.item().state, ContentState.APPROVED.value)
        self.assertTrue(self.client_approved())

    def test_the_removal_keeps_the_old_approval_in_the_history(self):
        self.client_approve()
        self.service.reschedule(
            self.owner_actor(), self.piece_id, when=MOVED, reason="Cliente pediu outro dia", confirmed=True
        )

        decisions = list(
            Approval.objects.filter(content_id=self.piece_id, stage=ApprovalStage.CLIENT.value)
            .order_by("created_at")
            .values_list("decision", flat=True)
        )
        self.assertEqual(decisions, [ApprovalDecision.APPROVED.value, ApprovalDecision.APPROVAL_REMOVED.value])
        removal = Approval.objects.get(content_id=self.piece_id, decision=ApprovalDecision.APPROVAL_REMOVED.value)
        self.assertEqual(removal.comment, "Cliente pediu outro dia")

    def test_a_scheduled_piece_cannot_change_its_planned_date(self):
        self.client_approve()
        self.service.schedule(self.owner_actor(), self.piece_id, when=SCHEDULED_FOR)

        with self.assertRaisesMessage(DomainError, "Remove the schedule before changing the planned date."):
            self.service.reschedule(self.owner_actor(), self.piece_id, when=MOVED, reason="Tarde", confirmed=True)

    def test_a_published_piece_cannot_change_its_planned_date(self):
        self.publish()

        with self.assertRaisesMessage(DomainError, "Published content cannot be changed. Undo the publication first."):
            self.service.reschedule(self.owner_actor(), self.piece_id, when=MOVED, reason="Tarde", confirmed=True)

    # --- edits -------------------------------------------------------------

    def test_an_edit_after_client_approval_asks_for_confirmation_and_saves_nothing(self):
        self.client_approve()

        with self.assertRaises(ConfirmationRequired):
            self.service.add_version(self.owner_actor(), self.piece_id, VersionData(caption="Nova legenda"))

        self.assertEqual(self.item().state, ContentState.APPROVED.value)
        self.assertEqual(self.item().versions.count(), 1)

    def test_a_confirmed_edit_removes_the_approval_and_asks_the_client_again(self):
        self.client_approve()

        self.service.add_version(
            self.owner_actor(), self.piece_id, VersionData(caption="Nova legenda"), confirmed=True
        )

        self.assertEqual(self.item().state, ContentState.INTERNAL_REVIEW.value)
        self.assertFalse(self.client_approved())
        self.assertEqual(self.item().versions.count(), 2)

    def test_an_edit_during_client_review_needs_no_confirmation(self):
        self.send_to_internal_review()
        self.service.decide_internal(self.owner_actor(), self.piece_id, approve=True)

        self.service.add_version(self.owner_actor(), self.piece_id, VersionData(caption="Nova legenda"))

        self.assertEqual(self.item().state, ContentState.INTERNAL_REVIEW.value)

    # --- undo publish ------------------------------------------------------

    def test_undo_publish_returns_the_piece_to_approved_and_clears_the_link(self):
        self.publish()

        self.service.undo_publish(self.owner_actor(), self.piece_id, reason="Marcado por engano")

        self.assertEqual(self.item().state, ContentState.APPROVED.value)
        self.assertEqual(self.item().published_url, "")
        self.assertIsNone(self.item().published_at)
        self.assertTrue(self.client_approved())

    def test_undo_publish_needs_a_reason(self):
        self.publish()

        with self.assertRaisesMessage(DomainError, "Explain why the publication is undone."):
            self.service.undo_publish(self.owner_actor(), self.piece_id, reason="  ")

    def test_only_a_published_piece_can_have_its_publication_undone(self):
        self.client_approve()

        with self.assertRaisesMessage(DomainError, "Only published content can have its publication undone."):
            self.service.undo_publish(self.owner_actor(), self.piece_id, reason="Engano")

    def test_a_piece_can_be_scheduled_again_after_undo(self):
        self.publish()
        self.service.undo_publish(self.owner_actor(), self.piece_id, reason="Engano")

        self.service.schedule(self.owner_actor(), self.piece_id, when=SCHEDULED_FOR)

        self.assertEqual(self.item().state, ContentState.SCHEDULED.value)

    # --- screens -----------------------------------------------------------

    def test_the_piece_page_asks_for_confirmation_when_the_client_approved(self):
        self.client_approve()
        self.client.force_login(self.owner.user)

        response = self.client.get(reverse("content_detail", args=[self.piece_id]))

        self.assertContains(response, 'data-confirm-approval="The client already approved this version.')
        self.assertContains(response, 'name="confirmed"')

    def test_a_planned_date_change_without_confirmation_is_refused_on_the_screen(self):
        self.client_approve()
        self.client.force_login(self.owner.user)

        self.client.post(reverse("content_reschedule", args=[self.piece_id]), {
            "planned_for": "2030-03-12T14:30", "reason": "Mudança",
        }, follow=True)

        self.assertEqual(self.item().planned_for, PLANNED)
        self.assertEqual(self.item().state, ContentState.APPROVED.value)

    def test_a_confirmed_planned_date_change_on_the_screen_removes_the_approval(self):
        self.client_approve()
        self.client.force_login(self.owner.user)

        self.client.post(reverse("content_reschedule", args=[self.piece_id]), {
            "planned_for": "2030-03-12T14:30", "reason": "Mudança", "confirmed": "1",
        }, follow=True)

        self.assertEqual(self.item().state, ContentState.INTERNAL_REVIEW.value)
        self.assertFalse(self.client_approved())

    def test_the_owner_is_told_that_the_client_approval_no_longer_applies(self):
        self.client_approve()
        self.client.force_login(self.owner.user)

        response = self.client.post(
            reverse("content_version", args=[self.piece_id]),
            {"caption": "Nova legenda", "cta": "", "script": "", "media_url": "", "confirmed": "1"},
            follow=True,
        )

        self.assertContains(response, "The client approval no longer applies to this version.")

    def test_undo_publish_is_offered_only_for_a_published_piece(self):
        self.publish()
        self.client.force_login(self.owner.user)

        response = self.client.get(reverse("content_detail", args=[self.piece_id]))

        self.assertContains(response, "Undo publication")
