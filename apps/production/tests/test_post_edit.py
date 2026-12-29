"""The post page with four tabs (DLV-033, PRO-050 to PRO-052, PRO-024).

Only a change the client sees makes a new version (PRO-051). Internal fields are saved without one.
A change after client approval asks for confirmation first (PRO-024). The team sees internal notes and the
move history on the Status tab; client messages are on Feedbacks, and neither reaches the client.
"""

from django.test import TestCase
from django.urls import reverse

from apps.clients.models import Campaign, Client
from apps.core.actors import actor_for
from apps.core.models import AuditEvent
from apps.core.testing import add_client_contact, make_organization, make_owner
from apps.production.comments import add_chat_message
from apps.production.composition import build_content_service
from apps.production.domain.content import ContentFormat, VersionData
from apps.production.domain.states import ContentState
from apps.production.models import ContentItem
from apps.production.tests.post_data import PLANNED_FOR, send_to_client


class PostEditBase(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.bakery = Client.objects.create(organization=self.agency, name="Padaria", client_approval_required=True)
        self.contact = add_client_contact(self.agency, self.bakery)
        self.service = build_content_service()
        self.piece_id = self.service.create(
            actor_for(self.owner),
            client_id=self.bakery.pk,
            networks=["instagram"],
            assignee_ids=[self.owner.user_id],
            planned_for=PLANNED_FOR,
            title="Post original",
            content_format=ContentFormat.FEED.value,
            version=VersionData(caption="Legenda", media_url=""),
        )
        self.client.force_login(self.owner.user)

    def item(self):
        return ContentItem.objects.get(pk=self.piece_id)

    def versions(self):
        return self.item().versions.count()

    def latest(self):
        return self.item().versions.order_by("-number").first()

    def url(self, tab="information"):
        return f"{reverse('content_edit', args=[self.piece_id])}?tab={tab}"

    def information(self, **overrides):
        data = {
            "tab": "information",
            "title": "Post original",
            "networks": ["instagram"],
            "formats": ["instagram:static"],
            "caption": "Legenda",
            "cta": "",
            "script": "",
            "assignees": [self.owner.user.pk],
            "campaign": "",
            "card_text": "",
            "art_reference": "",
        }
        data.update(overrides)
        return data

    def send_to_internal_review(self):
        actor = actor_for(self.owner)
        self.service.move_to(actor, self.piece_id, ContentState.PLANNED)
        self.service.move_to(actor, self.piece_id, ContentState.IN_PRODUCTION)
        self.service.move_to(actor, self.piece_id, ContentState.INTERNAL_REVIEW)

    def client_approve(self):
        self.send_to_internal_review()
        self.service.decide_internal(actor_for(self.owner), self.piece_id, approve=True)
        self.service.decide_client(actor_for(self.contact), self.piece_id, approve=True)
        self.assertEqual(self.item().state, ContentState.APPROVED.value)


class TabsTests(PostEditBase):
    def test_each_tab_opens(self):
        for tab, heading in (
            ("information", "Changing a field the client sees saves a new version"),
            ("media", "The media link is shown to the client"),
            ("status", "Post history"),
            ("feedbacks", "The post chat. The client sees these messages."),
        ):
            response = self.client.get(self.url(tab))
            self.assertEqual(response.status_code, 200, tab)
            self.assertContains(response, heading)

    def test_an_unknown_tab_opens_the_information_tab(self):
        response = self.client.get(reverse("content_edit", args=[self.piece_id]), {"tab": "nope"})
        self.assertContains(response, "Changing a field the client sees saves a new version")

    def test_the_piece_page_links_to_the_edit_page_for_people_who_can_change_it(self):
        response = self.client.get(reverse("content_detail", args=[self.piece_id]))
        self.assertContains(response, reverse("content_edit", args=[self.piece_id]))

    def test_the_client_cannot_open_the_edit_page(self):
        self.client.force_login(self.contact.user)
        self.assertEqual(self.client.get(self.url()).status_code, 403)

    def test_a_piece_of_another_agency_is_not_found(self):
        stranger = make_owner(make_organization("Outra agência"))
        self.client.force_login(stranger.user)
        self.assertEqual(self.client.get(self.url()).status_code, 404)


class InformationTabTests(PostEditBase):
    def test_internal_fields_save_without_a_version(self):
        response = self.client.post(
            reverse("content_edit", args=[self.piece_id]),
            self.information(card_text="Slide 1 — Slide 2", art_reference="https://drive.example/pasta"),
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.item().card_text, "Slide 1 — Slide 2")
        self.assertEqual(self.item().art_reference, "https://drive.example/pasta")
        self.assertEqual(self.versions(), 1)

    def test_a_title_change_makes_a_version_that_keeps_the_new_title(self):
        self.client.post(reverse("content_edit", args=[self.piece_id]), self.information(title="Post novo"))
        self.assertEqual(self.item().title, "Post novo")
        self.assertEqual(self.versions(), 2)
        self.assertEqual(self.latest().title, "Post novo")
        self.assertEqual(self.latest().caption, "Legenda")

    def test_a_network_change_makes_a_version_with_the_networks_it_shows(self):
        self.client.post(
            reverse("content_edit", args=[self.piece_id]),
            self.information(
                networks=["instagram", "linkedin"], formats=["instagram:static", "linkedin:static"]
            ),
        )
        self.assertEqual(self.versions(), 2)
        self.assertEqual(self.latest().networks, "instagram,linkedin")

    def test_a_format_change_makes_a_version(self):
        self.client.post(
            reverse("content_edit", args=[self.piece_id]),
            self.information(formats=["instagram:reels"]),
        )
        self.assertEqual(self.versions(), 2)
        self.assertEqual(self.latest().content_format, ContentFormat.REELS.value)

    def test_a_caption_change_makes_a_version(self):
        self.client.post(reverse("content_edit", args=[self.piece_id]), self.information(caption="Nova legenda"))
        self.assertEqual(self.latest().caption, "Nova legenda")

    def test_saving_the_same_client_visible_values_makes_no_version(self):
        self.client.post(reverse("content_edit", args=[self.piece_id]), self.information())
        self.assertEqual(self.versions(), 1)

    def test_an_invalid_form_saves_nothing(self):
        response = self.client.post(
            reverse("content_edit", args=[self.piece_id]), self.information(networks=[], title="Outro")
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.item().title, "Post original")
        self.assertEqual(self.versions(), 1)

    def test_a_campaign_of_another_client_is_refused(self):
        other = Client.objects.create(organization=self.agency, name="Loja")
        campaign = Campaign.objects.create(organization=self.agency, client=other, name="Outra campanha")
        response = self.client.post(
            reverse("content_edit", args=[self.piece_id]), self.information(campaign=campaign.pk, card_text="x")
        )
        self.assertEqual(response.status_code, 400)
        self.assertIsNone(self.item().campaign_id)

    def test_several_networks_are_saved(self):
        self.client.post(
            reverse("content_edit", args=[self.piece_id]),
            self.information(
                networks=["tiktok", "youtube"], formats=["tiktok:script", "youtube:script"], card_text="x"
            ),
        )
        self.assertEqual(
            sorted(self.item().networks.values_list("network", flat=True)), ["tiktok", "youtube"]
        )


class ApprovedPieceTests(PostEditBase):
    def test_a_visible_change_after_client_approval_asks_for_confirmation_and_saves_nothing(self):
        self.client_approve()
        response = self.client.post(
            reverse("content_edit", args=[self.piece_id]), self.information(caption="Nova legenda")
        )
        self.assertEqual(response.status_code, 400)
        self.assertContains(response, "already approved", status_code=400)
        self.assertEqual(self.item().state, ContentState.APPROVED.value)
        self.assertEqual(self.versions(), 1)

    def test_a_confirmed_change_removes_the_approval(self):
        self.client_approve()
        self.client.post(
            reverse("content_edit", args=[self.piece_id]),
            self.information(caption="Nova legenda", confirmed="1"),
        )
        self.assertEqual(self.item().state, ContentState.INTERNAL_REVIEW.value)
        self.assertEqual(self.versions(), 2)

    def test_an_internal_change_after_client_approval_needs_no_confirmation(self):
        self.client_approve()
        response = self.client.post(
            reverse("content_edit", args=[self.piece_id]), self.information(card_text="Interno")
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.item().state, ContentState.APPROVED.value)
        self.assertEqual(self.item().card_text, "Interno")


class MediaTabTests(PostEditBase):
    def test_a_new_link_makes_a_version(self):
        self.client.post(
            reverse("content_edit", args=[self.piece_id]),
            {"tab": "media", "media_url": "https://example.com/foto.jpg"},
        )
        self.assertEqual(self.versions(), 2)
        self.assertEqual(self.latest().media_url, "https://example.com/foto.jpg")

    def test_the_same_link_makes_no_version(self):
        self.client.post(reverse("content_edit", args=[self.piece_id]), {"tab": "media", "media_url": ""})
        self.assertEqual(self.versions(), 1)

    def test_a_bad_link_is_refused(self):
        response = self.client.post(
            reverse("content_edit", args=[self.piece_id]), {"tab": "media", "media_url": "não é um link"}
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.versions(), 1)


class StatusAndFeedbacksTests(PostEditBase):
    def test_status_shows_internal_notes_and_the_move_history(self):
        self.send_to_internal_review()
        self.client.post(
            reverse("content_comment", args=[self.piece_id]),
            {"body": "NOTA-INTERNA-XYZ", "next": self.url("status")},
        )
        response = self.client.get(self.url("status"))
        self.assertContains(response, "NOTA-INTERNA-XYZ")
        self.assertContains(response, "Stage changed")
        # PRO-037: the history uses the names people see, not the stored codes.
        self.assertContains(response, "In production → Internal review")
        self.assertNotContains(response, "internal_review →")

    def test_the_history_names_the_internal_fields_that_changed(self):
        """PRO-037."""
        AuditEvent.objects.create(
            organization=self.item().organization, entity_type="ContentItem", entity_id=self.piece_id,
            action="content.details_changed", metadata={"fields": ["assignee_ids", "card_text"]},
        )
        response = self.client.get(self.url("status"))
        self.assertContains(response, "Assignees, Card text")
        self.assertNotContains(response, "assignee_ids")

    def test_client_messages_are_on_feedbacks_and_not_among_the_internal_notes(self):
        # A client message is a chat message (D-63), written the way the portal writes it.
        add_chat_message(self.item(), "Gostei da legenda", author=self.contact.user)
        status = self.client.get(self.url("status"))
        feedbacks = self.client.get(self.url("feedbacks"))
        self.assertNotContains(status, "Gostei da legenda")
        self.assertContains(feedbacks, "Gostei da legenda")

    def test_a_note_returns_to_the_status_tab(self):
        response = self.client.post(
            reverse("content_comment", args=[self.piece_id]),
            {"body": "Ok", "next": self.url("status")},
        )
        self.assertRedirects(response, self.url("status"), fetch_redirect_response=False)

    def test_a_note_never_goes_to_another_address(self):
        response = self.client.post(
            reverse("content_comment", args=[self.piece_id]),
            {"body": "Ok", "next": "https://evil.example/"},
        )
        self.assertRedirects(response, reverse("content_detail", args=[self.piece_id]), fetch_redirect_response=False)


class ClientNeverSeesInternalFieldsTests(PostEditBase):
    def test_the_portal_does_not_show_card_text_or_art_reference_after_an_edit(self):
        self.client.post(
            reverse("content_edit", args=[self.piece_id]),
            self.information(card_text="CARD-SECRETO", art_reference="ARTE-SECRETA", title="Título público"),
        )
        send_to_client(self.owner, self.piece_id)
        self.client.force_login(self.contact.user)
        response = self.client.get(reverse("portal_detail", args=[self.piece_id]))
        self.assertNotContains(response, "CARD-SECRETO")
        self.assertNotContains(response, "ARTE-SECRETA")
        self.assertContains(response, "Título público")



class TeamFeedbacksOwnMessageTests(PostEditBase):
    """The team author edits or deletes their own chat message on the Feedbacks tab (DLV-033, POR-024)."""

    def setUp(self):
        super().setUp()
        self.content = self.item()
        self.comment = add_chat_message(self.content, "Mensagem do time", author=self.owner.user)

    def test_the_author_sees_the_edit_and_delete_controls_on_the_feedbacks_tab(self):
        response = self.client.get(self.url("feedbacks"))

        self.assertContains(response, reverse("content_comment_edit", args=[self.content.pk, self.comment.pk]))
        self.assertContains(response, reverse("content_comment_delete", args=[self.content.pk, self.comment.pk]))

    def test_the_author_edits_the_message_through_the_team_route(self):
        self.client.post(reverse("content_comment_edit", args=[self.content.pk, self.comment.pk]),
                         {"body": "Texto corrigido"})

        self.comment.refresh_from_db()
        self.assertEqual(self.comment.body, "Texto corrigido")
