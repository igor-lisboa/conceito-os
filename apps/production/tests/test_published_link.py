"""The link of a post the team published by hand is kept (TD-43, INT-010)."""

from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.clients.models import Client, ClientNetworkHandle
from apps.core.actors import actor_for
from apps.core.testing import make_organization, make_owner
from apps.production.board_settings import active_columns
from apps.production.composition import build_content_service
from apps.production.domain.content import ContentFormat, VersionData
from apps.production.domain.states import ContentState
from apps.production.models import ContentItem
from apps.production.tests.post_data import PLANNED_FOR


class PublishedLinkTests(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.bakery = Client.objects.create(organization=self.agency, name="Padaria", client_approval_required=False)
        self.service = build_content_service()
        content_id = self.service.create(
            actor_for(self.owner),
            client_id=self.bakery.pk,
            networks=["instagram"],
            assignee_ids=[self.owner.user_id],
            planned_for=PLANNED_FOR,
            title="Pão",
            content_format=ContentFormat.FEED.value,
            version=VersionData(caption="x"),
        )
        self.piece = ContentItem.objects.get(pk=content_id)
        owner = actor_for(self.owner)
        self.service.move_to(owner, self.piece.pk, ContentState.PLANNED)
        self.service.move_to(owner, self.piece.pk, ContentState.IN_PRODUCTION)
        self.service.move_to(owner, self.piece.pk, ContentState.INTERNAL_REVIEW)
        self.service.decide_internal(owner, self.piece.pk, approve=True)
        self.service.schedule(owner, self.piece.pk, when=timezone.now() + timedelta(days=1))

    def test_publishing_keeps_the_link_of_the_post(self):
        self.client.force_login(self.owner.user)
        self.client.post(
            reverse("content_action", args=[self.piece.pk, "mark_published"]),
            {"link": "https://www.instagram.com/p/abc123/"},
        )

        self.piece.refresh_from_db()
        self.assertEqual(self.piece.state, ContentState.PUBLISHED.value)
        self.assertEqual(self.piece.published_url, "https://www.instagram.com/p/abc123/")
        self.assertContains(self.client.get(reverse("content_detail", args=[self.piece.pk])), "Published post")

    def test_the_link_is_required_for_a_manual_publication(self):
        # Decided 2026-11-16 (TD-S6, answer 7A): the link is kept as proof of publication.
        self.client.force_login(self.owner.user)
        self.client.post(reverse("content_action", args=[self.piece.pk, "mark_published"]), {})

        self.piece.refresh_from_db()
        self.assertNotEqual(self.piece.state, ContentState.PUBLISHED.value)

    def test_a_malformed_link_is_refused_and_nothing_changes(self):
        self.client.force_login(self.owner.user)
        self.client.post(reverse("content_action", args=[self.piece.pk, "mark_published"]), {"link": "nope"})

        self.piece.refresh_from_db()
        self.assertEqual(self.piece.state, ContentState.SCHEDULED.value)

class OneLinkPerAccountTests(PublishedLinkTests):
    """PRO-062 (D-193, Igor 2A): a post on several accounts keeps the link of each one."""

    def setUp(self):
        super().setUp()
        self.accounts = [
            ClientNetworkHandle.objects.create(
                organization=self.agency, client=self.bakery, network="instagram", handle=handle, enabled=True
            )
            for handle in ("padaria", "padaria.rio")
        ]
        self.client.force_login(self.owner.user)

    def go_to(self, accounts):
        self.keys = [str(account.pk) for account in accounts]
        ContentItem.objects.filter(pk=self.piece.pk).update(network_accounts={"instagram": self.keys})

    def publish(self, **data):
        self.client.post(reverse("content_action", args=[self.piece.pk, "mark_published"]), data)
        self.piece.refresh_from_db()
        return self.piece

    def links(self):
        return {f"link_{key}": f"https://www.instagram.com/p/{number}/" for number, key in enumerate(self.keys)}

    # DAT-023
    def test_each_account_keeps_its_own_link(self):
        self.go_to(self.accounts)
        page = self.client.get(reverse("content_detail", args=[self.piece.pk]))
        self.assertContains(page, "Instagram: @padaria.rio")
        self.assertNotContains(page, 'name="link"')

        piece = self.publish(**self.links())

        self.assertEqual(piece.state, ContentState.PUBLISHED)
        self.assertEqual(piece.published_links, {key: self.links()[f"link_{key}"] for key in self.keys})
        self.assertEqual(piece.published_url, "https://www.instagram.com/p/0/")
        page = self.client.get(reverse("content_detail", args=[self.piece.pk]))
        for link in self.links().values():
            self.assertContains(page, f'href="{link}"')

    def test_a_missing_link_publishes_nothing(self):
        self.go_to(self.accounts)
        first = f"link_{self.keys[0]}"
        for data in ({}, {first: "https://www.instagram.com/p/0/"}, {"link": "https://www.instagram.com/p/0/"}):
            with self.subTest(data=data):
                piece = self.publish(**data)
                self.assertEqual(piece.state, ContentState.SCHEDULED)
                self.assertEqual(piece.published_links, {})

    def test_with_one_account_one_link_is_enough_and_it_is_that_accounts(self):
        self.go_to(self.accounts[:1])
        piece = self.publish(link="https://www.instagram.com/p/so/")
        self.assertEqual(piece.published_links, {self.keys[0]: "https://www.instagram.com/p/so/"})

    def test_the_board_and_the_status_tab_ask_for_each_link_too(self):
        self.go_to(self.accounts)
        board = self.client.get(reverse("content_board"))
        self.assertContains(board, "data-link-accounts")
        self.assertContains(board, "Instagram: @padaria.rio")
        self.assertContains(
            self.client.get(reverse("content_edit", args=[self.piece.pk]), {"tab": "status"}),
            f'name="link_{self.keys[1]}"',
        )
        published = next(c for c in active_columns(self.agency.pk) if c.kind == "published")
        url = reverse("content_move", args=[self.piece.pk])
        refused = self.client.post(
            url, {"column": published.pk, "link": "https://a.example/"}, headers={"X-Requested-With": "fetch"}
        )
        self.assertEqual(refused.status_code, 400)
        self.assertEqual(refused.json()["message"], "Enter the link to the published post on each account.")

        self.client.post(url, {"column": published.pk, **self.links()})
        self.piece.refresh_from_db()
        self.assertEqual(len(self.piece.published_links), 2)

    def test_undoing_the_publication_clears_every_link(self):
        self.go_to(self.accounts)
        self.publish(**self.links())
        self.client.post(
            reverse("content_action", args=[self.piece.pk, "undo_publish"]), {"comment": "Publicado por engano"}
        )
        self.piece.refresh_from_db()
        self.assertEqual((self.piece.published_url, self.piece.published_links), ("", {}))
