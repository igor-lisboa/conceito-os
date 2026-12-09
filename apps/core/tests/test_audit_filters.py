"""The audit log can be filtered by who did it and by action (AUTH-020)."""

from unittest.mock import patch

from django.test import TestCase
from django.urls import reverse

from apps.accounts.roles import Role
from apps.core.models import AuditEvent
from apps.core.testing import make_membership, make_organization, make_owner


class AuditFilterTests(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.bruno = make_membership(self.agency, Role.CREATIVE, username="bruno")
        self.bruno_user = self.bruno.user
        AuditEvent.objects.create(
            organization=self.agency, actor=self.owner.user, action="client.created",
            entity_type="Client", entity_id=1, metadata={},
        )
        AuditEvent.objects.create(
            organization=self.agency, actor=self.bruno_user, action="content.state_changed",
            entity_type="ContentItem", entity_id=2, metadata={},
        )
        self.client.force_login(self.owner.user)

    def test_filtering_by_who_shows_only_that_person_events(self):
        response = self.client.get(reverse("audit_log"), {"who": self.bruno_user.pk})

        self.assertContains(response, "content.state_changed")
        self.assertNotContains(response, "client.created")

    def test_the_who_list_offers_people_who_appear_in_the_log(self):
        response = self.client.get(reverse("audit_log"))

        self.assertContains(response, self.bruno_user.email)
        self.assertContains(response, self.owner.user.email)

    def test_a_person_from_another_organization_is_not_a_valid_choice(self):
        other = make_owner(make_organization("Outra"))

        response = self.client.get(reverse("audit_log"), {"who": other.user.pk})

        self.assertNotContains(response, "client.created")
        self.assertNotContains(response, "content.state_changed")

    def test_a_malformed_who_shows_no_events_rather_than_all_of_them(self):
        response = self.client.get(reverse("audit_log"), {"who": "not-an-id"})

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "client.created")

    def test_filtering_by_who_and_action_together(self):
        response = self.client.get(reverse("audit_log"), {"who": self.owner.user.pk, "action": "content."})

        self.assertNotContains(response, "client.created")
        self.assertNotContains(response, "content.state_changed")

    def test_the_action_filter_still_matches_by_prefix(self):
        response = self.client.get(reverse("audit_log"), {"action": "client."})

        self.assertContains(response, "client.created")
        self.assertNotContains(response, "content.state_changed")

    def test_filtering_by_client_shows_its_record_briefing_and_pieces(self):
        from apps.clients.models import Client, ClientBriefing
        from apps.production.models import ContentItem

        padaria = Client.objects.create(organization=self.agency, name="Padaria")
        loja = Client.objects.create(organization=self.agency, name="Loja")
        briefing = ClientBriefing.objects.create(organization=self.agency, client=padaria)
        piece = ContentItem.objects.create(
            organization=self.agency, client=padaria, title="Post", channel="instagram",
            content_format="feed", owner=None,
        )
        loja_piece = ContentItem.objects.create(
            organization=self.agency, client=loja, title="Outro", channel="instagram", content_format="feed",
        )
        AuditEvent.objects.create(organization=self.agency, actor=self.owner.user, action="client.updated",
                                  entity_type="Client", entity_id=padaria.pk, metadata={})
        AuditEvent.objects.create(organization=self.agency, actor=self.owner.user, action="briefing.updated",
                                  entity_type="ClientBriefing", entity_id=briefing.pk, metadata={})
        AuditEvent.objects.create(organization=self.agency, actor=self.owner.user, action="content.state_changed",
                                  entity_type="ContentItem", entity_id=piece.pk, metadata={})
        AuditEvent.objects.create(organization=self.agency, actor=self.owner.user, action="content.state_changed",
                                  entity_type="ContentItem", entity_id=loja_piece.pk, metadata={})

        response = self.client.get(reverse("audit_log"), {"client": padaria.pk})

        self.assertContains(response, "client.updated")
        self.assertContains(response, "briefing.updated")
        events = list(response.context["events"])
        self.assertEqual(len(events), 3)
        self.assertNotIn(str(loja_piece.pk), [str(e.entity_id) for e in events])

    def test_a_client_of_another_organization_is_not_a_valid_choice(self):
        from apps.clients.models import Client

        foreign = Client.objects.create(organization=make_organization("Outra"), name="Alheia")

        response = self.client.get(reverse("audit_log"), {"client": foreign.pk})

        self.assertEqual(len(response.context["events"]), 0)

    def test_the_period_filter_uses_the_day_of_each_event(self):
        from datetime import timedelta

        from django.utils import timezone

        # Audit rows are append-only, so the old event is written with a backdated clock instead.
        forty_days_ago = timezone.now() - timedelta(days=40)
        with patch("django.utils.timezone.now", return_value=forty_days_ago):
            AuditEvent.objects.create(organization=self.agency, actor=self.owner.user, action="old.event",
                                      entity_type="Client", entity_id=self.owner.pk, metadata={})
        day = timezone.localdate()

        response = self.client.get(reverse("audit_log"), {"date_from": day.isoformat(), "date_to": day.isoformat()})

        self.assertContains(response, "client.created")
        self.assertNotContains(response, "old.event")

    def test_an_end_date_before_the_start_date_shows_an_error(self):
        response = self.client.get(reverse("audit_log"), {"date_from": "2026-12-10", "date_to": "2026-12-01"})

        self.assertContains(response, "The end date cannot be before the start date.")
        self.assertEqual(len(response.context["events"]), 0)
