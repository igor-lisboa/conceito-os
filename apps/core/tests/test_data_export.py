"""A copy of one person's data, as JSON (SEC-009, D-101, DLV-095)."""

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.accounts import team
from apps.accounts.models import Membership
from apps.accounts.roles import Role
from apps.clients.models import Client, ClientAccess
from apps.core.data_export import DATA_EXPORTED
from apps.core.models import AuditEvent
from apps.core.testing import User, make_membership, make_organization, make_owner
from apps.crm.models import Lead
from apps.portal.models import ClientChatMessage
from apps.production.models import Approval, Comment, ContentItem, ContentVersion
from apps.tasks.models import Task


class PersonalDataExportTests(TestCase):
    def setUp(self):
        self.agency = make_organization("Agência")
        self.owner = make_owner(self.agency)
        self.bakery = Client.objects.create(organization=self.agency, name="Padaria")
        self.bia = make_membership(self.agency, Role.CREATIVE, username="bia")
        Membership.objects.filter(pk=self.bia.pk).update(phone="+55 11 91234-5678", job_title="Designer")
        ClientAccess.objects.create(organization=self.agency, client=self.bakery, membership=self.bia)
        self.post = ContentItem.objects.create(
            organization=self.agency, client=self.bakery, title="Pão", content_format="static",
        )
        self.post.assignees.add(self.bia.user)
        Comment.objects.create(organization=self.agency, content=self.post, author=self.bia.user, body="Meu texto")
        Comment.objects.create(organization=self.agency, content=self.post, author=self.owner.user, body="Da dona")
        ClientChatMessage.objects.create(
            organization=self.agency, client=self.bakery, author=self.bia.user, body="Apagada",
            deleted_at=timezone.now(),
        )
        Task.objects.create(organization=self.agency, title="Arte", owner=self.bia.user)

    def export(self, member=None):
        """The person's own copy, or an owner's copy of `member`."""
        if member is None:
            return self.client.post(reverse("account_data_export"))
        return self.client.post(reverse("team_data_export", args=[member.pk]))

    def test_a_person_downloads_their_own_data(self):
        self.client.force_login(self.bia.user)

        response = self.export()

        self.assertEqual(response["Content-Disposition"], 'attachment; filename="my-data.json"')
        self.assertEqual(response["Cache-Control"], "no-store")
        data = response.json()
        self.assertEqual(data["account"]["email"], "bia@example.com")
        self.assertEqual(data["profile"]["phone"], "+55 11 91234-5678")
        self.assertEqual([row["client"] for row in data["clients"]], ["Padaria"])
        self.assertEqual([row["text"] for row in data["comments_and_post_chat"]], ["Meu texto"])
        self.assertEqual([row["text"] for row in data["client_chat"]], ["Apagada"])
        self.assertEqual([row["title"] for row in data["posts_assigned"]], ["Pão"])
        self.assertEqual([row["title"] for row in data["tasks"]], ["Arte"])

    def test_a_client_does_not_get_the_reason_the_team_wrote_for_an_approval_in_their_name(self):
        """POR-029: a manual approval keeps the client person as its author and the team's words as its comment."""
        shopper = make_membership(self.agency, Role.CLIENT, username="freguesa")
        version = ContentVersion.objects.create(organization=self.agency, content=self.post, number=1, title="Pão")
        for words, recorder in (("MOTIVO-INTERNO", self.owner.user), ("Adorei", None)):
            Approval.objects.create(
                organization=self.agency, content=self.post, version=version, stage="client", decision="approved",
                actor=shopper.user, comment=words, recorded_by=recorder,
            )
        self.client.force_login(shopper.user)

        decisions = self.export().json()["decisions"]

        self.assertEqual([row["comment"] for row in decisions], ["", "Adorei"])

    def test_it_never_has_a_password_or_what_others_wrote(self):
        self.client.force_login(self.bia.user)

        text = self.export().content.decode()

        self.assertNotIn(self.bia.user.password, text)
        self.assertNotIn("Da dona", text)
        self.assertNotIn(self.owner.user.email, text)

    def test_another_companys_data_stays_out(self):
        elsewhere = make_organization("Concorrente")
        Membership.objects.create(user=self.bia.user, organization=elsewhere, role=Role.OWNER)
        Task.objects.create(organization=elsewhere, title="Segredo", owner=self.bia.user)
        self.client.force_login(self.owner.user)

        text = self.export(self.bia).content.decode()

        self.assertNotIn("Segredo", text)
        self.assertNotIn("Concorrente", text)

    def test_the_owner_exports_a_member_and_a_removed_one(self):
        self.client.force_login(self.owner.user)
        self.assertEqual(self.export(self.bia).json()["account"]["email"], "bia@example.com")

        team.remove_member(self.owner, self.bia)

        self.assertContains(self.client.get(reverse("team_list")), reverse("team_data_export", args=[self.bia.pk]))
        self.assertIsNotNone(self.export(self.bia).json()["profile"]["access_removed"])

    def test_only_an_owner_exports_someone_else(self):
        for role in (Role.ACCOUNT_MANAGER, Role.CREATIVE, Role.FREELANCER, Role.CLIENT):
            self.client.force_login(make_membership(self.agency, role).user)
            self.assertIn(self.export(self.bia).status_code, (302, 403), role)

    def test_a_person_of_another_company_is_not_found(self):
        self.client.force_login(make_owner(make_organization("Outra")).user)

        self.assertEqual(self.export(self.bia).status_code, 404)

    def test_an_end_client_downloads_their_own_data(self):
        person = make_membership(self.agency, Role.CLIENT, username="cliente")
        self.client.force_login(person.user)

        self.assertContains(self.client.get(reverse("account")), "Download my data")
        self.assertEqual(self.export().json()["account"]["email"], "cliente@example.com")

    def test_a_platform_administrator_without_a_company_gets_the_account(self):
        admin = User.objects.create_superuser(username="root", email="root@example.com", password="x")
        self.client.force_login(admin)

        self.assertEqual(list(self.export().json()), ["account"])

    def test_every_export_is_audited_without_the_data(self):
        self.client.force_login(self.bia.user)
        self.export()
        self.client.force_login(self.owner.user)
        self.export(self.bia)

        events = AuditEvent.objects.filter(action=DATA_EXPORTED, entity_id=self.bia.pk).order_by("created_at")
        self.assertEqual([(event.actor, event.metadata) for event in events],
                         [(self.bia.user, {"own": True}), (self.owner.user, {"own": False})])

    def test_an_export_is_never_a_plain_link(self):
        """POST only: a link from another site cannot trigger a download that is written to the audit trail."""
        self.client.force_login(self.owner.user)

        self.assertEqual(self.client.get(reverse("account_data_export")).status_code, 405)
        self.assertEqual(self.client.get(reverse("team_data_export", args=[self.bia.pk])).status_code, 405)


class LeadDataExportTests(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.lead = Lead.objects.create(organization=self.agency, name="Ana Souza", contact="ana@example.com")
        Task.objects.create(organization=self.agency, lead=self.lead, title="Ligar para Ana")
        self.url = reverse("lead_data_export", args=[self.lead.pk])

    def test_crm_people_download_a_leads_data(self):
        self.client.force_login(self.owner.user)

        self.assertContains(self.client.get(reverse("lead_detail", args=[self.lead.pk])), self.url)
        data = self.client.post(self.url).json()

        self.assertEqual(data["lead"]["contact"], "ana@example.com")
        self.assertEqual([task["title"] for task in data["tasks"]], ["Ligar para Ana"])
        event = AuditEvent.objects.get(action="lead.data_exported")
        self.assertNotIn("Ana", str(event.metadata))

    def test_people_without_crm_access_and_other_companies_do_not(self):
        self.client.force_login(make_membership(self.agency, Role.ACCOUNT_MANAGER).user)
        self.assertEqual(self.client.post(self.url).status_code, 403)

        self.client.force_login(make_owner(make_organization("Outra")).user)
        self.assertEqual(self.client.post(self.url).status_code, 404)
