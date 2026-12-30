"""Board columns with kinds (DLV-030, PRO-026, PRO-027, PRO-030, G-02).

Acceptance from the plan: every existing piece lands in the right column, and technical states do not change.
"""

import importlib

from django.apps import apps as global_apps
from django.test import TestCase

from apps.clients.models import Client
from apps.core.actors import actor_for
from apps.core.testing import make_organization, make_owner
from apps.production.board import archive_column, column_id_for, ensure_standard_columns
from apps.production.composition import build_content_service
from apps.production.domain.board import STANDARD_COLUMNS
from apps.production.domain.content import ContentFormat, VersionData
from apps.production.domain.states import ContentState
from apps.production.models import BoardColumn, ContentItem
from apps.production.tests.post_data import PLANNED_FOR


class StandardColumnsTests(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.bakery = Client.objects.create(organization=self.agency, name="Padaria")

    def test_a_new_organization_gets_the_twelve_standard_columns_in_order(self):
        ensure_standard_columns(self.agency.pk)
        columns = list(BoardColumn.objects.filter(organization=self.agency).order_by("position"))
        self.assertEqual([c.standard_key for c in columns], [key for key, _kind in STANDARD_COLUMNS])
        self.assertEqual(len(columns), 12)
        kinds = {c.standard_key: c.kind for c in columns}
        self.assertEqual(kinds["cronograma"], "work")
        self.assertEqual(kinds["aprovacao"], "client_approval")
        self.assertEqual(kinds["ajuste"], "adjustment")
        self.assertEqual(kinds["aprovado"], "approved")
        self.assertEqual(kinds["programado"], "scheduled")
        self.assertEqual(kinds["publicado"], "published")

    def test_standard_columns_are_created_once(self):
        ensure_standard_columns(self.agency.pk)
        ensure_standard_columns(self.agency.pk)
        self.assertEqual(BoardColumn.objects.filter(organization=self.agency).count(), 12)

    def test_a_removed_column_is_not_recreated_behind_the_owners_back(self):
        columns = ensure_standard_columns(self.agency.pk)
        archive_column(columns["design"])
        ensure_standard_columns(self.agency.pk)
        self.assertEqual(BoardColumn.objects.filter(organization=self.agency, standard_key="design").count(), 1)
        self.assertEqual(
            column_id_for(self.agency.pk, ContentState.IN_PRODUCTION),
            BoardColumn.objects.get(organization=self.agency, standard_key="gravacao").pk,
        )

    # EVT-005
    def test_each_state_lands_in_its_column(self):
        expected = {
            ContentState.DRAFT: "cronograma",
            ContentState.INTERNAL_REVIEW: "revisao",
            ContentState.CLIENT_REVIEW: "aprovacao",
            ContentState.CHANGES_REQUESTED: "ajuste",
            ContentState.FAILED: "ajuste",
            ContentState.APPROVED: "aprovado",
            ContentState.SCHEDULED: "programado",
            ContentState.PUBLISHED: "publicado",
        }
        for state, key in expected.items():
            with self.subTest(state=state):
                column = BoardColumn.objects.get(pk=column_id_for(self.agency.pk, state))
                self.assertEqual(column.standard_key, key)

    def test_a_card_in_a_work_column_stays_when_its_state_is_still_work(self):
        revisao = BoardColumn.objects.get(pk=column_id_for(self.agency.pk, ContentState.INTERNAL_REVIEW))
        self.assertEqual(
            column_id_for(self.agency.pk, ContentState.IN_PRODUCTION, revisao.pk), revisao.pk,
        )

    def test_unset_when_the_column_of_its_state_was_removed(self):
        columns = ensure_standard_columns(self.agency.pk)
        archive_column(columns["programado"])
        self.assertIsNone(column_id_for(self.agency.pk, ContentState.SCHEDULED))

    def test_a_new_piece_starts_in_cronograma_and_keeps_its_draft_state(self):
        content_id = build_content_service().create(
            actor_for(self.owner), client_id=self.bakery.pk, title="Pão",
            networks=["instagram"],
            assignee_ids=[self.owner.user_id],
            planned_for=PLANNED_FOR,
            content_format=ContentFormat.FEED.value, version=VersionData(caption="x"),
        )
        item = ContentItem.objects.select_related("column").get(pk=content_id)
        self.assertEqual(item.column.standard_key, "cronograma")
        self.assertEqual(item.state, ContentState.DRAFT.value)


class ExistingPiecesMigrationTests(TestCase):
    """Runs the migration's data step on pieces in every state. Its frozen mapping must agree with the rules."""

    def test_every_existing_piece_lands_in_the_right_column_and_states_do_not_change(self):
        agency = make_organization()
        owner = make_owner(agency)
        bakery = Client.objects.create(organization=agency, name="Padaria")
        pieces = {}
        for state in ContentState:
            content_id = build_content_service().create(
                actor_for(owner), client_id=bakery.pk, title=state.value,
                networks=["instagram"],
                assignee_ids=[owner.user_id],
                planned_for=PLANNED_FOR,
                content_format=ContentFormat.FEED.value, version=VersionData(caption="x"),
            )
            ContentItem.objects.filter(pk=content_id).update(state=state.value, column=None)
            pieces[state.value] = content_id
        BoardColumn.objects.filter(organization=agency).delete()

        migration = importlib.import_module("apps.production.migrations.0009_board_columns")
        migration.create_standard_columns_and_map_pieces(global_apps, None)

        expected_key = {
            "draft": "cronograma", "planned": "cronograma", "in_production": "gravacao",
            "internal_review": "revisao", "client_review": "aprovacao", "changes_requested": "ajuste",
            "failed": "ajuste", "approved": "aprovado", "scheduled": "programado", "published": "publicado",
        }
        for state, content_id in pieces.items():
            item = ContentItem.objects.select_related("column").get(pk=content_id)
            with self.subTest(state=state):
                self.assertEqual(item.column.standard_key, expected_key[state])
                self.assertEqual(item.state, state)
        self.assertEqual(BoardColumn.objects.filter(organization=agency).count(), 12)
