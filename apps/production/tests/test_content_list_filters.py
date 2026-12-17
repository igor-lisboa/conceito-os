"""Content list filters: stage, client, date and client approval (PRO-020).

The date is the scheduled date, or the planned date when nothing is scheduled. Client approval
refers to the current version: a new version needs a new approval (PRO-007, PRO-013).
"""

import datetime as dt

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.accounts.roles import Role
from apps.clients.models import Client, ClientAccess
from apps.core.actors import actor_for
from apps.core.testing import make_membership, make_organization, make_owner
from apps.production.composition import build_content_service
from apps.production.domain.content import ApprovalDecision, ApprovalStage, ContentFormat, VersionData
from apps.production.domain.states import ContentState
from apps.production.models import Approval, ContentItem, ContentVersion
from apps.production.tests.post_data import PLANNED_FOR


class ContentListFilterTests(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.service = build_content_service()
        self.bakery = Client.objects.create(organization=self.agency, name="Padaria", client_approval_required=True)
        self.shop = Client.objects.create(organization=self.agency, name="Loja", client_approval_required=False)
        self.draft = self.piece("Rascunho", self.bakery)
        self.waiting = self.piece("Esperando cliente", self.bakery)
        self.approved = self.piece("Aprovado pelo cliente", self.bakery)
        self.no_approval = self.piece("Sem aprovação do cliente", self.shop)
        ContentItem.objects.filter(pk=self.waiting.pk).update(state=ContentState.CLIENT_REVIEW.value)
        ContentItem.objects.filter(pk=self.approved.pk).update(state=ContentState.APPROVED.value)
        version = ContentVersion.objects.get(content=self.approved, number=1)
        Approval.objects.create(
            organization=self.agency, content=self.approved, version=version,
            stage=ApprovalStage.CLIENT.value, decision=ApprovalDecision.APPROVED.value,
        )

    def piece(self, title, client):
        content_id = self.service.create(
            actor_for(self.owner),
            client_id=client.pk,
            networks=["instagram"],
            assignee_ids=[self.owner.user_id],
            planned_for=PLANNED_FOR,
            title=title,
            content_format=ContentFormat.FEED.value,
            version=VersionData(caption="x"),
        )
        return ContentItem.objects.get(pk=content_id)

    def titles(self, params=None):
        self.client.force_login(self.owner.user)
        response = self.client.get(reverse("content_list"), params or {})
        self.assertEqual(response.status_code, 200)
        return {item.title for item in response.context["items"]}

    def test_no_filter_shows_everything(self):
        self.assertEqual(
            self.titles(), {"Rascunho", "Esperando cliente", "Aprovado pelo cliente", "Sem aprovação do cliente"}
        )

    def test_filters_by_stage(self):
        self.assertEqual(self.titles({"state": ContentState.CLIENT_REVIEW.value}), {"Esperando cliente"})

    def test_filters_by_client(self):
        self.assertEqual(
            self.titles({"client": self.shop.pk}), {"Sem aprovação do cliente"}
        )

    def test_filters_by_client_approval_of_the_current_version(self):
        self.assertEqual(self.titles({"client_approval": "approved"}), {"Aprovado pelo cliente"})
        self.assertEqual(self.titles({"client_approval": "waiting"}), {"Esperando cliente"})
        self.assertEqual(self.titles({"client_approval": "not_required"}), {"Sem aprovação do cliente"})

    def test_a_new_version_removes_the_client_approval(self):
        self.client.force_login(self.owner.user)
        self.service.add_version(
            actor_for(self.owner), self.approved.pk, version=VersionData(caption="novo texto")
        )
        self.assertEqual(self.titles({"client_approval": "approved"}), set())

    def test_filters_by_date_using_the_planned_date_when_nothing_is_scheduled(self):
        when = timezone.make_aware(dt.datetime(2026, 12, 20, 10, 0))
        # Every piece gets the shared test date on creation; only the draft keeps a date here.
        ContentItem.objects.exclude(pk=self.draft.pk).update(planned_for=None)
        ContentItem.objects.filter(pk=self.draft.pk).update(planned_for=when)
        self.assertEqual(self.titles({"date_from": "2026-12-20", "date_to": "2026-12-20"}), {"Rascunho"})
        self.assertEqual(self.titles({"date_from": "2026-12-21"}), set())

    def test_the_scheduled_date_is_used_when_present(self):
        planned = timezone.make_aware(dt.datetime(2026, 12, 1, 10, 0))
        scheduled = timezone.make_aware(dt.datetime(2026, 12, 30, 9, 0))
        ContentItem.objects.filter(pk=self.draft.pk).update(
            planned_for=planned, scheduled_for=scheduled, state=ContentState.SCHEDULED.value
        )
        self.assertEqual(self.titles({"date_from": "2026-12-30", "date_to": "2026-12-30"}), {"Rascunho"})
        self.assertEqual(self.titles({"date_from": "2026-12-01", "date_to": "2026-12-01"}), set())

    def test_end_date_before_start_date_is_an_error_and_shows_everything(self):
        self.client.force_login(self.owner.user)
        response = self.client.get(
            reverse("content_list"), {"date_from": "2026-12-20", "date_to": "2026-12-01"}
        )
        self.assertTrue(response.context["filter_form"].errors)
        self.assertEqual(len(response.context["items"]), 4)

    def test_client_choices_are_only_the_clients_this_person_can_see(self):
        ana = make_membership(self.agency, Role.CREATIVE, username="ana")
        ClientAccess.objects.create(organization=self.agency, client=self.bakery, membership=ana)
        self.client.force_login(ana.user)
        response = self.client.get(reverse("content_list"))
        queryset = response.context["filter_form"].fields["client"].queryset
        self.assertEqual(list(queryset.values_list("pk", flat=True)), [self.bakery.pk])

    def test_a_piece_of_another_client_stays_hidden_even_with_its_id(self):
        ana = make_membership(self.agency, Role.CREATIVE, username="ana")
        ClientAccess.objects.create(organization=self.agency, client=self.bakery, membership=ana)
        self.client.force_login(ana.user)
        # The other client is not an allowed choice, so the filter is not applied; the list is
        # still limited to what this person can see, and the other client's piece is absent.
        response = self.client.get(reverse("content_list"), {"client": self.shop.pk})
        titles = {item.title for item in response.context["items"]}
        self.assertNotIn("Sem aprovação do cliente", titles)
        self.assertEqual(titles, {"Rascunho", "Esperando cliente", "Aprovado pelo cliente"})

    def test_the_list_shows_date_and_client_approval_columns(self):
        self.client.force_login(self.owner.user)
        content = self.client.get(reverse("content_list")).content.decode()
        self.assertIn("Client approval", content)
        self.assertIn("Approved by client", content)
        self.assertIn("Not required", content)
