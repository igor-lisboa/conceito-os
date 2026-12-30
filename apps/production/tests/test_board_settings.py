"""Owner's column settings (DLV-031, PRO-028 to PRO-031, G-02).

Acceptance from the plan: rule columns cannot be removed; Publicado cannot change; a removed column sends its cards
to Unset with its history kept; "Restore standard columns" brings the default back.
"""

from django.test import TestCase
from django.urls import reverse

from apps.accounts.roles import Role
from apps.clients.models import Client
from apps.core.actors import actor_for
from apps.core.audit import AuditEvent
from apps.core.exceptions import DomainError
from apps.core.testing import make_membership, make_organization, make_owner
from apps.production import board_settings as service
from apps.production.composition import build_content_service
from apps.production.domain.content import ContentFormat, VersionData
from apps.production.models import BoardColumn, ContentItem
from apps.production.tests.post_data import PLANNED_FOR


class BoardSettingsRulesTests(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.service = service
        self.columns = {c.standard_key or c.name: c for c in service.active_columns(self.agency.pk)}

    def column(self, key):
        return BoardColumn.objects.get(organization=self.agency, standard_key=key)

    def test_rule_columns_cannot_be_removed(self):
        for key in ("aprovacao", "ajuste", "aprovado", "programado"):
            with self.subTest(key=key), self.assertRaises(DomainError):
                service.remove_column(self.owner, self.column(key).pk)

    # PRO-029
    def test_publicado_cannot_change(self):
        publicado = self.column("publicado")
        with self.assertRaises(DomainError):
            service.remove_column(self.owner, publicado.pk)
        with self.assertRaises(DomainError):
            service.rename_column(self.owner, publicado.pk, "Feito")
        with self.assertRaises(DomainError):
            service.move_column(self.owner, publicado.pk, "up")

    def test_nothing_moves_past_publicado(self):
        with self.assertRaises(DomainError):
            service.move_column(self.owner, self.column("programado").pk, "down")
        self.assertEqual(self.column("publicado").position, 11)

    def test_added_column_is_work_and_goes_last_of_the_work_columns(self):
        added = service.add_column(self.owner, "Roteiro")
        self.assertEqual(added.kind, "work")
        self.assertEqual(added.name, "Roteiro")
        self.assertLess(added.position, self.column("publicado").position)
        self.assertEqual(self.column("publicado").position, 12)
        self.assertEqual([c.position for c in service.active_columns(self.agency.pk)],
                         list(range(len(service.active_columns(self.agency.pk)))))

    def test_rename_and_move_a_work_column(self):
        service.rename_column(self.owner, self.column("design").pk, "Arte")
        self.column("design").refresh_from_db()
        self.assertEqual(self.column("design").name, "Arte")
        before = self.column("design").position
        service.move_column(self.owner, self.column("design").pk, "up")
        self.assertEqual(self.column("design").position, before - 1)

    def test_saving_the_name_that_is_shown_keeps_the_standard_name(self):
        """The page shows the translated name; pressing Rename without a change must not freeze it in one language."""
        column = self.column("revisao_copy")
        service.rename_column(self.owner, column.pk, service.column_label(column))
        self.assertEqual(self.column("revisao_copy").name, "")

    def test_the_page_shows_the_names_the_board_shows(self):
        self.client.force_login(self.owner.user)
        page = self.client.get(reverse("board_settings"))
        self.assertContains(page, 'value="Copy review"')
        self.assertNotContains(page, "Revisao_Copy")

    def test_empty_or_long_name_is_refused(self):
        with self.assertRaises(DomainError):
            service.add_column(self.owner, "   ")
        with self.assertRaises(DomainError):
            service.add_column(self.owner, "x" * 41)

    # DAT-014
    def test_removing_a_work_column_sends_its_cards_to_unset_and_keeps_history(self):
        bakery = Client.objects.create(organization=self.agency, name="Padaria")
        content_id = build_content_service().create(
            actor_for(self.owner), client_id=bakery.pk, title="Pão",
            networks=["instagram"],
            assignee_ids=[self.owner.user_id],
            planned_for=PLANNED_FOR,
            content_format=ContentFormat.FEED.value, version=VersionData(caption="x"),
        )
        item = ContentItem.objects.get(pk=content_id)
        self.assertEqual(item.column.standard_key, "cronograma")
        service.remove_column(self.owner, self.column("cronograma").pk)
        item.refresh_from_db()
        self.assertIsNone(item.column)
        self.assertEqual(item.state, "draft")
        removed = BoardColumn.objects.get(organization=self.agency, standard_key="cronograma")
        self.assertIsNotNone(removed.archived_at)
        self.assertTrue(AuditEvent.objects.filter(action="board_column.removed", entity_id=removed.pk).exists())

    def test_the_last_work_column_cannot_be_removed(self):
        for key in ("cronograma", "revisao_copy", "copia_aprovada", "gravacao", "edicao", "design"):
            service.remove_column(self.owner, self.column(key).pk)
        with self.assertRaises(DomainError):
            service.remove_column(self.owner, self.column("revisao").pk)

    def test_restore_brings_the_standard_set_back_in_order(self):
        service.remove_column(self.owner, self.column("design").pk)
        service.add_column(self.owner, "Extra")
        service.restore_standard_columns(self.owner)
        self.assertIsNone(BoardColumn.objects.get(organization=self.agency, standard_key="design").archived_at)
        active = service.active_columns(self.agency.pk)
        standard_order = [c.standard_key for c in active if c.standard_key]
        self.assertEqual(standard_order[0], "cronograma")
        self.assertEqual(standard_order[-1], "publicado")
        self.assertEqual(active[-2].name, "Extra")
        self.assertEqual(active[-1].standard_key, "publicado")


class BoardSettingsAccessTests(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.creative = make_membership(self.agency, Role.CREATIVE)
        self.manager = make_membership(self.agency, Role.ACCOUNT_MANAGER)

    def test_only_the_owner_reaches_the_settings(self):
        self.client.force_login(self.owner.user)
        self.assertEqual(self.client.get(reverse("board_settings")).status_code, 200)
        for member in (self.creative, self.manager):
            with self.subTest(role=member.role):
                self.client.force_login(member.user)
                self.assertEqual(self.client.get(reverse("board_settings")).status_code, 403)
                response = self.client.post(reverse("board_column_action"), {"action": "add", "name": "Nope"})
                self.assertEqual(response.status_code, 403)
        self.assertFalse(BoardColumn.objects.filter(name="Nope").exists())

    def test_owner_adds_a_column_through_the_endpoint_and_it_is_audited(self):
        self.client.force_login(self.owner.user)
        response = self.client.post(reverse("board_column_action"), {"action": "add", "name": "Roteiro"}, follow=True)
        self.assertContains(response, "Roteiro")
        self.assertTrue(AuditEvent.objects.filter(action="board_column.added").exists())

    def test_a_refused_action_shows_the_message_and_changes_nothing(self):
        self.client.force_login(self.owner.user)
        service.active_columns(self.agency.pk)  # the standard set is created on first use
        publicado = BoardColumn.objects.get(organization=self.agency, standard_key="publicado")
        response = self.client.post(
            reverse("board_column_action"), {"action": "remove", "column": publicado.pk}, follow=True,
        )
        self.assertEqual(response.status_code, 200)
        publicado.refresh_from_db()
        self.assertIsNone(publicado.archived_at)

    def test_the_board_links_to_the_columns_page_for_the_owner_only(self):
        """PRO-028: the page had no link to it from anywhere."""
        manager = make_membership(self.agency, Role.ACCOUNT_MANAGER, username="gerente-colunas")
        for person, shown in ((self.owner, True), (manager, False)):
            with self.subTest(role=person.role):
                self.client.force_login(person.user)
                page = self.client.get(reverse("content_board")).content.decode()
                self.assertEqual(f'href="{reverse("board_settings")}"' in page, shown)
