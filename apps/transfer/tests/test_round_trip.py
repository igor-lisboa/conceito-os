"""A client leaves one instance and arrives whole in another (DTR-001 to DTR-008)."""

import json
from unittest.mock import patch

from django.core import mail
from django.test import TestCase

from apps.accounts.models import Membership, User
from apps.accounts.roles import Role
from apps.clients.models import Client
from apps.core.models import AuditEvent
from apps.core.testing import make_organization
from apps.portal.models import ApprovalLink
from apps.production.models import BoardColumn, ContentItem
from apps.tasks.models import Task
from apps.transfer import exporting
from apps.transfer.errors import TransferRefused
from apps.transfer.exporting import export_page, summary
from apps.transfer.importing import import_page
from apps.transfer.registry import IMPORTED

from .sample import LINK_TOKEN, NOW, Sample, make_target, wipe


def all_pages(client):
    """The pages as they travel: through JSON text."""
    pages, cursor = [], ""
    while cursor is not None:
        pages.append(json.loads(json.dumps(export_page(client, cursor))))
        cursor = pages[-1]["next"]
    return pages


def rows_in(pages):
    return {row["fields"]["id"]: row for page in pages for row in page["rows"]}


class RoundTripTests(TestCase):
    def setUp(self):
        self.sample = Sample()
        self.client_id = self.sample.client.pk
        self.pages = all_pages(self.sample.client)
        self.counts = summary(self.sample.client)["rows"]
        self.creative_before = str(self.sample.creative.user_id)
        self.creative_member_before = str(self.sample.creative.pk)
        self.column_before = str(self.sample.column.pk)
        self.category_before = str(self.sample.category.pk)
        self.agency_before = str(self.sample.agency.pk)
        wipe()
        self.agency, self.owner, self.creative = make_target()

    def bring(self, pages=None, **options):
        return [import_page(self.agency, page, **options) for page in (pages or self.pages)]

    def test_every_record_arrives_with_every_value(self):
        self.bring()
        client = Client.objects.get(pk=self.client_id)
        self.assertEqual(summary(client)["rows"], self.counts)

        # What the second instance would export is what the first one sent, with its own ids of the shared records.
        changed = {
            self.agency_before: str(self.agency.pk),
            self.creative_before: str(self.creative.user_id),
            self.creative_member_before: str(self.creative.pk),
        }
        before = json.dumps(rows_in(self.pages), sort_keys=True)
        for old, new in changed.items():
            before = before.replace(old, new)
        before, after = json.loads(before), json.loads(json.dumps(rows_in(all_pages(client)), sort_keys=True))
        for row in (*before.values(), *after.values()):
            if row["table"] == "portal.ApprovalLink":
                row["fields"].pop("revoked_at")  # it arrives revoked, see below
        self.maxDiff = None
        self.assertEqual(after, before)

    def test_times_deleted_records_and_authors_are_kept(self):
        self.bring()
        post = ContentItem.all_objects.get(title="Apagado")
        self.assertEqual((post.deleted_at, post.planned_for), (NOW, NOW))
        self.assertEqual(post.deleted_by, self.creative.user)
        task = Task.objects.get(title="Fotografar")
        self.assertEqual(task.cancel_details["deleted_by_user_id"], str(self.creative.user_id))
        self.assertEqual(list(task.content.assignees.all()), [self.creative.user])

    def test_people_get_no_power_from_the_copy(self):
        """DTR-005, DTR-006: no password, no staff, and the team arrives without access."""
        User.objects.filter(pk=self.creative.user_id).update(first_name="Bia")
        results = self.bring()
        self.creative.refresh_from_db()
        self.assertEqual((self.creative.role, self.creative.user.first_name), (Role.FREELANCER.value, "Bia"))
        arrived = User.objects.exclude(pk__in=[self.creative.user_id, self.owner.user_id])
        self.assertEqual(arrived.count(), 2)  # the first agency's owner, and the client's contact
        for person in arrived:
            self.assertFalse(person.has_usable_password() or person.is_staff or person.is_superuser)
        former_owner = Membership.all_objects.get(organization=self.agency, user__in=arrived, role=Role.OWNER)
        self.assertIsNotNone(former_owner.deleted_at)
        self.assertEqual({e for r in results for e in r["without_access"]}, {former_owner.user.email})
        contact = Membership.objects.get(organization=self.agency, role=Role.CLIENT)
        self.assertEqual(contact.client_accesses.get().client_id, self.client_id)
        self.assertEqual(mail.outbox, [])

    def test_the_approval_link_arrives_revoked_and_its_token_never_leaves(self):
        """DTR-006."""
        self.assertNotIn(LINK_TOKEN, json.dumps(self.pages))
        self.assertNotIn("a" * 64, json.dumps(self.pages))
        self.bring()
        link = ApprovalLink.objects.get()
        self.assertIsNotNone(link.revoked_at)
        self.assertEqual(link.token, "")

    def test_shared_columns_are_matched_and_published_stays_last(self):
        self.bring()
        columns = BoardColumn.objects.filter(organization=self.agency, archived_at__isnull=True).order_by("position")
        self.assertEqual(columns.count(), 13)  # the 12 standard ones, and the agency's own
        self.assertEqual(columns.last().kind, "published")
        self.assertEqual(str(ContentItem.objects.get(title="Pão de queijo").column_id), self.column_before)

    def test_another_clients_records_stay_behind(self):
        self.assertNotIn("Segredo do outro", json.dumps(self.pages))
        self.assertNotIn("Outro cliente", json.dumps(self.pages))

    def test_the_same_pages_can_be_sent_again(self):
        """DTR-008: nothing is doubled, and a change made here is kept unless a replacement is asked for."""
        self.bring()
        Client.objects.filter(pk=self.client_id).update(niche="Mudou aqui")
        again = self.bring()
        self.assertEqual(sum(result["created"] + result["replaced"] for result in again), 0)
        self.assertEqual(Client.objects.get(pk=self.client_id).niche, "Mudou aqui")

        self.bring(replace=True)
        client = Client.objects.get(pk=self.client_id)
        self.assertEqual(client.niche, "")
        self.assertEqual(summary(client)["rows"], self.counts)
        self.assertEqual(AuditEvent.objects.filter(action=IMPORTED, entity_id=self.client_id).count(), 3)


class PagingTests(TestCase):
    def test_small_pages_carry_the_same_records_once(self):
        """DTR-001: by number of rows, and by size."""
        client = Sample().client
        whole = rows_in(all_pages(client))
        for limit in ({"PAGE_ROWS": 2}, {"PAGE_ROWS": 1}, {"PAGE_BYTES": 1500}, {"PAGE_BYTES": 1}):
            with self.subTest(**limit), patch.multiple(exporting, **limit):
                pages = all_pages(client)
                self.assertGreater(len(pages), 5)
                self.assertEqual(sum(len(page["rows"]) for page in pages), len(whole))
                self.assertEqual(rows_in(pages), whole)

    def test_small_pages_can_be_imported_one_by_one(self):
        with patch.multiple(exporting, PAGE_ROWS=1):
            sample = Sample()
            pages, counts, client_id = all_pages(sample.client), summary(sample.client)["rows"], sample.client.pk
        wipe()
        agency, _owner, _creative = make_target()
        for page in pages:
            import_page(agency, page)
        self.assertEqual(summary(Client.objects.get(pk=client_id))["rows"], counts)


class RefusalTests(TestCase):
    def setUp(self):
        self.sample = Sample()

    def test_a_link_to_another_clients_record_is_emptied_and_reported(self):
        """DTR-004."""
        self.sample.lead.client = self.sample.other
        self.sample.lead.save()
        pages = all_pages(self.sample.client)
        self.assertEqual(
            {(item["table"], item["field"]) for page in pages for item in page["left_behind"]},
            {("tasks.Task", "lead"), ("crm.Proposal", "lead")},
        )

    def test_a_record_of_another_organization_is_never_touched(self):
        """SEC-002: the same ids, sent to an organization that does not own them."""
        page = all_pages(self.sample.client)[0]
        with self.assertRaisesMessage(TransferRefused, "belongs to another organization"):
            import_page(make_organization("Outra"), page, replace=True)
        self.assertEqual(Client.objects.get(pk=self.sample.client.pk).organization, self.sample.agency)

    def test_a_link_into_another_organization_is_refused(self):
        page = all_pages(self.sample.client)[0]
        stranger = make_organization("Outra")
        theirs = Client.objects.create(name="Deles", organization=stranger)
        post = ContentItem.objects.create(organization=stranger, client=theirs, title="X", planned_for=NOW)
        for row in page["rows"]:
            if row["table"] == "tasks.Task":
                row["fields"]["content_id"] = str(post.pk)
        with self.assertRaisesMessage(TransferRefused, "belongs to another organization"):
            import_page(self.sample.agency, page, replace=True)

    def test_a_refused_page_saves_nothing(self):
        page = all_pages(self.sample.client)[0]
        wipe()
        agency, _owner, _creative = make_target()
        page["rows"][-1]["fields"]["created_at"] = "ontem"
        with self.assertRaises(TransferRefused):
            import_page(agency, page)
        self.assertEqual((Client.objects.count(), ContentItem.objects.count(), User.objects.count()), (0, 0, 2))

    def test_another_version_of_the_project_is_refused(self):
        """DTR-007."""
        page = {**all_pages(self.sample.client)[0], "schema": "older"}
        with self.assertRaisesMessage(TransferRefused, "same version"):
            import_page(self.sample.agency, page)

    def test_a_client_with_the_same_name_is_refused_with_a_clear_message(self):
        page = all_pages(self.sample.client)[0]
        wipe()
        agency, _owner, _creative = make_target()
        Client.objects.create(name="Padaria", organization=agency)
        with self.assertRaisesMessage(TransferRefused, "already called Padaria"):
            import_page(agency, page)
        self.assertEqual(Client.objects.count(), 1)

    def test_a_later_page_alone_is_refused(self):
        with patch.multiple(exporting, PAGE_ROWS=1):
            page = all_pages(self.sample.client)[1]
        wipe()
        with self.assertRaisesMessage(TransferRefused, "is not here"):
            import_page(make_organization("Destino"), page)

    def test_a_malformed_page_is_refused(self):
        good = all_pages(self.sample.client)[0]
        for broken in ([], {}, {"schema": good["schema"]}, {**good, "rows": [{"table": "accounts.User"}]},
                       {**good, "client": "x"}, {**good, "shared": {}}, {**good, "rows": [3]}):
            with self.subTest(str(broken)[:40]), self.assertRaises(TransferRefused):
                import_page(self.sample.agency, broken)
