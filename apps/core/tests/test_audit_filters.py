"""The audit log can be filtered by who did it, action, client and period (AUTH-020).

UXC-09: nothing is listed on arrival; results come only after Filter, with a client and a date range.
UXC-10: five events a page, with the pagination at the bottom of the results.
"""

from datetime import timedelta
from unittest.mock import patch

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.accounts.roles import Role
from apps.clients.models import Client, ClientBriefing
from apps.core.models import AuditEvent
from apps.core.testing import make_membership, make_organization, make_owner
from apps.production.models import ContentItem


class AuditFilterTests(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.bruno = make_membership(self.agency, Role.CREATIVE, username="bruno")
        self.bruno_user = self.bruno.user
        self.padaria = Client.objects.create(organization=self.agency, name="Padaria")
        self.loja = Client.objects.create(organization=self.agency, name="Loja")
        self.briefing = ClientBriefing.objects.create(organization=self.agency, client=self.padaria)
        self.piece = ContentItem.objects.create(
            organization=self.agency, client=self.padaria, title="Post", content_format="static",
        )
        self.loja_piece = ContentItem.objects.create(
            organization=self.agency, client=self.loja, title="Outro", content_format="static",
        )
        # Padaria's events: created (owner), a piece change (Bruno), a client update and a briefing update (owner).
        self.event(self.owner.user, "client.created", "Client", self.padaria.pk)
        self.event(self.bruno_user, "content.state_changed", "ContentItem", self.piece.pk)
        self.event(self.owner.user, "client.updated", "Client", self.padaria.pk)
        self.event(self.owner.user, "briefing.updated", "ClientBriefing", self.briefing.pk)
        # Loja's event: not in Padaria's search.
        self.event(self.owner.user, "content.state_changed", "ContentItem", self.loja_piece.pk)
        self.client.force_login(self.owner.user)

    def event(self, actor, action, entity_type, entity_id):
        return AuditEvent.objects.create(
            organization=self.agency, actor=actor, action=action,
            entity_type=entity_type, entity_id=entity_id, metadata={},
        )

    def search(self, **params):
        """A search as the form sends it: Padaria and yesterday to today, unless the test changes them."""
        today = timezone.localdate()
        query = {
            "client": self.padaria.pk,
            "date_from": (today - timedelta(days=1)).isoformat(),
            "date_to": (today + timedelta(days=1)).isoformat(),
        }
        query.update(params)
        return self.client.get(reverse("audit_log"), query)

    def test_nothing_is_listed_on_arrival(self):
        response = self.client.get(reverse("audit_log"))

        self.assertEqual(len(response.context["events"]), 0)
        self.assertContains(response, "Choose a client and a date range, then press Show results.")

    def test_a_search_without_a_client_or_dates_lists_nothing(self):
        response = self.client.get(reverse("audit_log"), {"who": self.bruno_user.pk})

        self.assertEqual(len(response.context["events"]), 0)
        self.assertNotContains(response, "content.state_changed")

    def test_the_who_list_offers_people_who_appear_in_the_log(self):
        response = self.client.get(reverse("audit_log"))

        self.assertContains(response, f'value="{self.bruno_user.pk}">bruno</option>')
        self.assertContains(response, f'value="{self.owner.user.pk}">')

    def test_filtering_by_who_shows_only_that_person_events(self):
        response = self.search(who=self.bruno_user.pk)

        self.assertContains(response, "content.state_changed")
        self.assertNotContains(response, "client.created")

    def test_a_person_from_another_organization_is_not_a_valid_choice(self):
        other = make_owner(make_organization("Outra"))

        response = self.search(who=other.user.pk)

        self.assertEqual(len(response.context["events"]), 0)

    def test_a_malformed_who_shows_no_events_rather_than_all_of_them(self):
        response = self.search(who="not-an-id")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context["events"]), 0)

    def test_filtering_by_who_and_action_together(self):
        response = self.search(who=self.owner.user.pk, action="content.")

        self.assertEqual(len(response.context["events"]), 0)

    def test_the_action_filter_still_matches_by_prefix(self):
        response = self.search(action="client.")

        self.assertContains(response, "client.created")
        self.assertNotContains(response, "content.state_changed")

    def test_filtering_by_client_shows_its_record_briefing_and_pieces(self):
        response = self.search()

        self.assertContains(response, "client.updated")
        self.assertContains(response, "briefing.updated")
        events = list(response.context["events"])
        self.assertEqual(len(events), 4)
        self.assertNotIn(str(self.loja_piece.pk), [str(e.entity_id) for e in events])

    def test_a_client_of_another_organization_is_not_a_valid_choice(self):
        foreign = Client.objects.create(organization=make_organization("Outra"), name="Alheia")

        response = self.search(client=foreign.pk)

        self.assertEqual(len(response.context["events"]), 0)

    def test_the_period_filter_uses_the_day_of_each_event(self):
        # Audit rows are append-only, so the old event is written with a backdated clock instead.
        forty_days_ago = timezone.now() - timedelta(days=40)
        with patch("django.utils.timezone.now", return_value=forty_days_ago):
            self.event(self.owner.user, "old.event", "Client", self.padaria.pk)
        day = timezone.localdate()

        response = self.search(date_from=day.isoformat(), date_to=day.isoformat())

        self.assertContains(response, "client.created")
        self.assertNotContains(response, "old.event")

    def test_an_end_date_before_the_start_date_shows_an_error(self):
        response = self.search(date_from="2026-12-10", date_to="2026-12-01")

        self.assertContains(response, "The end date cannot be before the start date.")
        self.assertEqual(len(response.context["events"]), 0)

    def test_a_search_without_a_date_range_is_refused(self):
        # The Filter button always sends every field, empty or not.
        response = self.client.get(reverse("audit_log"), {"client": self.padaria.pk, "date_from": "", "date_to": ""})

        self.assertEqual(len(response.context["events"]), 0)
        self.assertContains(response, "Check the filters")

    def test_results_are_five_to_a_page_with_pagination_at_the_bottom(self):
        for number in range(7):
            self.event(self.owner.user, f"client.note_{number}", "Client", self.padaria.pk)

        first = self.search()
        second = self.search(page=2)

        self.assertEqual(len(first.context["events"]), 5)
        self.assertEqual(first.context["page_obj"].paginator.num_pages, 3)
        self.assertContains(first, 'aria-label="Pages"')
        self.assertContains(first, "Page 1 of 3")
        self.assertEqual(len(second.context["events"]), 5)
        self.assertContains(second, "Previous page")
