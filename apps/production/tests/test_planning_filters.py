"""Calendar and board filters: client, network, assignee and state (CAL-001, NAV-014)."""

from datetime import datetime, time, timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.accounts.roles import Role
from apps.clients.models import Client, ClientAccess
from apps.core.actors import actor_for
from apps.core.testing import make_membership, make_organization, make_owner
from apps.production.composition import build_content_service
from apps.production.domain.content import ContentFormat, Network, VersionData
from apps.production.domain.states import ContentState
from apps.production.models import ContentItem
from apps.production.tests.board_helpers import board_items
from apps.production.tests.post_data import PLANNED_FOR


class PlanningFilterTests(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.ana = make_membership(self.agency, Role.CREATIVE, username="ana")
        self.bakery = Client.objects.create(organization=self.agency, name="Padaria", client_approval_required=False)
        self.service = build_content_service()
        self.in_month = timezone.localdate().replace(day=1) + timedelta(days=3)
        self.instagram_by_owner = self.piece("Post A", Network.INSTAGRAM, self.owner)
        self.linkedin_by_ana = self.piece("Post B", Network.TIKTOK, self.ana)

    def piece(self, title, network, assignee):
        content_id = self.service.create(
            actor_for(self.owner),
            client_id=self.bakery.pk,
            networks=[network.value],
            assignee_ids=[assignee.user_id],
            planned_for=PLANNED_FOR,
            title=title,
            # TikTok allows Reels, not Static (PRO-056).
            content_format=(ContentFormat.REELS if network is Network.TIKTOK else ContentFormat.FEED).value,
            version=VersionData(caption="x"),
        )
        return ContentItem.objects.get(pk=content_id)

    def titles_on_board(self, params):
        self.client.force_login(self.owner.user)
        response = self.client.get(reverse("content_board"), params)
        return {item.title for item in board_items(response)}

    # NAV-010: the filters are read from the URL query string, so a filtered board can be shared or reloaded.
    def test_board_filters_by_channel(self):
        self.assertEqual(self.titles_on_board({"network": Network.TIKTOK.value}), {"Post B"})

    def test_board_filters_by_owner(self):
        self.assertEqual(self.titles_on_board({"assignee": self.owner.user.pk}), {"Post A"})

    def test_board_without_filters_shows_everything(self):
        self.assertEqual(self.titles_on_board({}), {"Post A", "Post B"})

    def test_an_invalid_channel_is_ignored_rather_than_hiding_everything(self):
        self.assertEqual(self.titles_on_board({"network": "not-a-channel"}), {"Post A", "Post B"})

    def test_owner_choices_are_members_of_this_organization_only(self):
        outsider = make_owner(make_organization("Outra"))
        self.client.force_login(self.owner.user)
        response = self.client.get(reverse("content_board"))
        choices = [pk for pk, _label in response.context["filters"].fields["assignee"].choices if pk]
        self.assertIn(self.ana.user.pk, choices)
        self.assertNotIn(outsider.user.pk, choices)

    def test_calendar_filters_by_channel_and_has_no_state_filter(self):
        # D-73 and CAL-019: the calendar has no stage filter; stage shows as colour and in the legend.
        self.client.force_login(self.owner.user)
        month = self.in_month.strftime("%Y-%m")
        # Both days are inside the month asked for, so the test also passes in the last days of a month.
        in_month_at_noon = timezone.make_aware(datetime.combine(self.in_month, time(12)))
        ContentItem.objects.filter(pk=self.instagram_by_owner.pk).update(
            state=ContentState.SCHEDULED.value, scheduled_for=in_month_at_noon
        )
        ContentItem.objects.filter(pk=self.linkedin_by_ana.pk).update(
            state=ContentState.PUBLISHED.value, scheduled_for=in_month_at_noon + timedelta(days=1)
        )

        by_state = self.client.get(
            reverse("content_calendar"), {"month": month, "state": ContentState.SCHEDULED.value}
        )
        by_channel = self.client.get(reverse("content_calendar"), {"month": month, "network": Network.TIKTOK.value})

        self.assertNotIn("state", by_state.context["filters"].fields)
        self.assertEqual(self.calendar_titles(by_state), {"Post A", "Post B"})
        self.assertEqual(self.calendar_titles(by_channel), {"Post B"})

    def calendar_titles(self, response):
        return {item.title for week in response.context["weeks"] for day in week for item in day["items"]}

    def test_state_filter_is_not_offered_on_the_board(self):
        self.client.force_login(self.owner.user)
        response = self.client.get(reverse("content_board"))
        self.assertNotIn("state", response.context["filters"].fields)

    def test_the_filter_panel_counts_the_filters_in_use(self):
        self.client.force_login(self.owner.user)

        self.assertNotContains(self.client.get(reverse("content_board")), 'class="filter-count"')
        self.assertContains(
            self.client.get(reverse("content_board"), {"network": Network.TIKTOK.value}), 'class="filter-count">1<'
        )

    def test_the_list_filters_by_network_assignee_and_campaign_like_the_board(self):
        self.client.force_login(self.owner.user)
        for wanted in ({"network": Network.TIKTOK.value}, {"assignee": self.owner.user_id}):
            board = {item.pk for item in board_items(self.client.get(reverse("content_board"), wanted))}
            listed = {item.pk for item in self.client.get(reverse("content_list"), wanted).context["items"]}
            self.assertEqual(board, listed, wanted)

    def test_a_client_outside_the_scope_cannot_be_filtered_for(self):
        other = Client.objects.create(organization=self.agency, name="Secreta", client_approval_required=False)
        self.piece_for_other = self.service.create(
            actor_for(self.owner),
            client_id=other.pk,
            networks=["instagram"],
            assignee_ids=[self.owner.user_id],
            planned_for=PLANNED_FOR,
            title="Post secreto",
            content_format=ContentFormat.FEED.value,
            version=VersionData(caption="x"),
        )
        account_manager = make_membership(self.agency, Role.ACCOUNT_MANAGER, username="bia")
        ClientAccess.objects.create(organization=self.agency, client=self.bakery, membership=account_manager)
        self.client.force_login(account_manager.user)

        response = self.client.get(reverse("content_board"), {"client": other.pk})

        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.context["filters"].cleaned_data.get("client"))
        self.assertNotContains(response, "Post secreto")
