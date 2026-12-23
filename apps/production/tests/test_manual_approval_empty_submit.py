"""An approval recorded by hand needs who approved and where it came from (PRO-039, DLV-035).

An empty submit must not report success and must record nothing. Found by the UI flow test of 2026-12-23
(finding 2: 'Registrar aprovação' with nothing filled in).
"""

from django.contrib.messages import get_messages
from django.test import TestCase
from django.urls import reverse

from apps.clients.models import Client
from apps.core.actors import actor_for
from apps.core.testing import make_organization, make_owner
from apps.production.composition import build_content_service
from apps.production.domain.content import ContentFormat, VersionData
from apps.production.models import Approval
from apps.production.tests.post_data import PLANNED_FOR


class ManualApprovalEmptySubmitTests(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.bakery = Client.objects.create(organization=self.agency, name="Padaria")
        self.content_id = build_content_service().create(
            actor_for(self.owner),
            client_id=self.bakery.pk,
            title="Post sem aprovação",
            networks=["instagram"],
            content_format=ContentFormat.FEED.value,
            assignee_ids=[self.owner.user_id],
            planned_for=PLANNED_FOR,
            version=VersionData(caption="Legenda"),
        )
        self.client.force_login(self.owner.user)

    def test_an_empty_submit_records_nothing_and_says_so(self):
        response = self.client.post(reverse("content_manual_approval", args=[self.content_id]), {}, follow=True)

        messages = [str(m) for m in get_messages(response.wsgi_request)]
        self.assertIn("Check the fields you entered.", messages)
        self.assertNotIn("Approval recorded.", messages)
        self.assertFalse(Approval.objects.filter(content_id=self.content_id).exists())
