from django.test import TestCase
from django.urls import reverse

from apps.accounts.roles import Role
from apps.clients.models import Client
from apps.core.models import AuditEvent
from apps.core.testing import make_membership, make_organization, make_owner


class AuditLogScreenTests(TestCase):
    def setUp(self):
        from datetime import timedelta

        from django.utils import timezone

        from apps.production.models import ContentItem

        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.padaria = Client.objects.create(organization=self.agency, name="Padaria")
        self.piece = ContentItem.objects.create(
            organization=self.agency, client=self.padaria, title="Post", content_format="static",
        )
        AuditEvent.objects.create(
            organization=self.agency,
            actor=self.owner.user,
            action="content.state_changed",
            entity_type="ContentItem",
            entity_id=self.piece.pk,
            metadata={"from": "draft", "to": "planned"},
        )
        AuditEvent.objects.create(
            organization=self.agency,
            actor=self.owner.user,
            action="client.created",
            entity_type="Client",
            entity_id=self.padaria.pk,
            metadata={},
        )
        today = timezone.localdate()
        # UXC-09: a search needs a client and a date range.
        self.search = {
            "client": self.padaria.pk,
            "date_from": (today - timedelta(days=1)).isoformat(),
            "date_to": (today + timedelta(days=1)).isoformat(),
        }

    def test_owner_sees_nothing_on_arrival_and_the_client_events_after_a_search(self):
        self.client.force_login(self.owner.user)
        self.assertNotContains(self.client.get(reverse("audit_log")), "content.state_changed")
        response = self.client.get(reverse("audit_log"), self.search)
        self.assertContains(response, "content.state_changed")
        self.assertContains(response, "client.created")

    def test_filter_by_action_prefix(self):
        self.client.force_login(self.owner.user)
        response = self.client.get(reverse("audit_log"), {**self.search, "action": "content."})
        self.assertContains(response, "content.state_changed")
        self.assertNotContains(response, "client.created")

    def test_events_of_another_organization_are_not_shown(self):
        other = make_owner(make_organization("Outra"))
        AuditEvent.objects.create(
            organization=other.organization,
            actor=other.user,
            action="secret.other-agency",
            entity_type="Client",
            entity_id=9,
            metadata={},
        )
        self.client.force_login(self.owner.user)
        self.assertNotContains(self.client.get(reverse("audit_log")), "secret.other-agency")

    def test_only_owners_can_read_the_log(self):
        manager = make_membership(self.agency, Role.ACCOUNT_MANAGER)
        self.client.force_login(manager.user)
        self.assertEqual(self.client.get(reverse("audit_log")).status_code, 403)
