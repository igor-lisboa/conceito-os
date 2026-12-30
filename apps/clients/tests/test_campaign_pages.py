"""Managing a client's campaigns and the team's chat about them (CAL-001, D-169)."""

import datetime as dt

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.accounts.roles import Role
from apps.clients.campaigns import selectable_campaigns
from apps.clients.models import Campaign, CampaignMessage, Client, ClientAccess
from apps.core.models import AuditEvent
from apps.core.testing import make_membership, make_organization, make_owner
from apps.core.timezones import company_today
from apps.production.forms import ContentForm
from apps.production.models import ContentItem
from apps.production.planning import PlanningFilterForm


class CampaignBase(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.bakery = Client.objects.create(organization=self.agency, name="Padaria")
        self.shop = Client.objects.create(organization=self.agency, name="Loja")
        self.creative = make_membership(self.agency, Role.CREATIVE, username="criativa")
        self.person = make_membership(self.agency, Role.CLIENT, username="cliente")
        for member in (self.creative, self.person):
            ClientAccess.objects.create(organization=self.agency, client=self.bakery, membership=member)
        today = company_today(self.agency)
        day = dt.timedelta(days=1)
        self.active = self.campaign("Páscoa", starts_on=today - day, ends_on=today)
        self.upcoming = self.campaign("Natal", starts_on=today + day)
        self.past = self.campaign("Carnaval", ends_on=today - day)
        self.deleted = self.campaign("Apagada")
        self.deleted.delete()
        self.client.force_login(self.owner.user)

    def campaign(self, name, **data):
        return Campaign.objects.create(organization=self.agency, client=self.bakery, name=name, **data)

    def url(self, name, campaign, *extra, client=None):
        return reverse(name, args=[(client or self.bakery).pk, campaign.pk, *extra])


class CampaignChoiceTests(CampaignBase):
    # CLI-025
    def test_past_and_deleted_campaigns_cannot_be_chosen_anywhere(self):
        offered = {self.active, self.upcoming}

        self.assertEqual(set(selectable_campaigns(self.owner)), offered)
        self.assertEqual(set(ContentForm(membership=self.owner).fields["campaign"].queryset), offered)
        self.assertEqual(set(PlanningFilterForm(membership=self.owner).fields["campaign"].queryset), offered)

    def test_the_server_refuses_a_past_campaign_on_a_new_post(self):
        self.client.post(reverse("content_create"), {
            "client": self.bakery.pk, "campaign": self.past.pk, "title": "Fora do prazo", "networks": ["instagram"],
            "assignees": [self.owner.user.pk], "planned_for": "2027-01-20T12:00", "formats": ["instagram:static"],
        })

        self.assertFalse(ContentItem.objects.filter(title="Fora do prazo").exists())

    def test_a_post_keeps_the_ended_campaign_it_already_has(self):
        self.assertIn(self.past, selectable_campaigns(self.owner, keep=self.past.pk))


class CampaignPagesTests(CampaignBase):
    def test_the_client_page_shows_the_open_campaigns_and_the_way_in(self):
        response = self.client.get(reverse("client_detail", args=[self.bakery.pk]))

        self.assertContains(response, "Páscoa")
        self.assertContains(response, "Natal")
        self.assertNotContains(response, "Carnaval")
        self.assertContains(response, reverse("client_campaigns", args=[self.bakery.pk]))

    def test_each_tab_lists_its_own_campaigns(self):
        url = reverse("client_campaigns", args=[self.bakery.pk])
        for show, campaign in (
            ("active", self.active), ("upcoming", self.upcoming), ("past", self.past), ("deleted", self.deleted),
        ):
            self.assertEqual(self.client.get(url, {"show": show}).context["campaigns"], [campaign])

    def test_editing_saves_the_details_and_is_audited(self):
        self.client.post(self.url("campaign_edit", self.active), {
            "name": "Páscoa 2027", "starts_on": "", "ends_on": "", "objective": "Vender ovos",
            "brief": "Bastidores e receitas", "audience": "Famílias", "reference_url": "https://example.test/pasta",
        })

        response = self.client.get(self.url("campaign_detail", self.active))
        for text in ("Páscoa 2027", "Vender ovos", "Bastidores e receitas", "Famílias"):
            self.assertContains(response, text)
        self.assertTrue(AuditEvent.objects.filter(action="campaign.updated").exists())

    def test_deleting_is_soft_keeps_who_did_it_and_can_be_restored(self):
        self.client.post(self.url("campaign_delete", self.active))

        gone = Campaign.all_objects.get(pk=self.active.pk)
        self.assertIsNotNone(gone.deleted_at)
        self.assertEqual(gone.deleted_by, self.owner.user)
        self.assertEqual(self.client.get(self.url("campaign_detail", self.active)).status_code, 200)

        self.client.post(self.url("campaign_restore", self.active))

        self.assertTrue(Campaign.objects.filter(pk=self.active.pk).exists())
        self.assertEqual(
            set(AuditEvent.objects.values_list("action", flat=True)) & {"campaign.deleted", "campaign.restored"},
            {"campaign.deleted", "campaign.restored"},
        )

    def test_a_creative_cannot_restore(self):
        self.client.force_login(self.creative.user)

        self.assertEqual(self.client.post(self.url("campaign_restore", self.deleted)).status_code, 403)

    def test_a_campaign_is_not_found_under_another_client_or_for_someone_without_access(self):
        self.assertEqual(self.client.get(self.url("campaign_detail", self.active, client=self.shop)).status_code, 404)
        outsider = make_membership(self.agency, Role.ACCOUNT_MANAGER, username="sem-padaria")
        self.client.force_login(outsider.user)
        for name in ("campaign_detail", "campaign_edit", "campaign_chat_thread"):
            self.assertEqual(self.client.get(self.url(name, self.active)).status_code, 404)
        for name in ("campaign_delete", "campaign_chat"):
            self.assertEqual(self.client.post(self.url(name, self.active), {"body": "x"}).status_code, 404)


class CampaignChatTests(CampaignBase):
    def message(self, body="Vamos de receita?", author=None):
        return CampaignMessage.objects.create(
            organization=self.agency, campaign=self.active, author=(author or self.owner).user, body=body
        )

    def test_the_team_talks_in_the_campaign(self):
        self.client.post(self.url("campaign_chat", self.active), {"body": "Vamos de receita?"})
        self.client.force_login(self.creative.user)

        self.assertContains(self.client.get(self.url("campaign_detail", self.active)), "Vamos de receita?")

    # CLI-026
    def test_the_client_never_reaches_the_campaign_or_its_chat(self):
        message = self.message()
        self.client.force_login(self.person.user)

        for name in ("campaign_detail", "campaign_chat_thread"):
            self.assertEqual(self.client.get(self.url(name, self.active)).status_code, 403)
        self.assertEqual(self.client.post(self.url("campaign_chat", self.active), {"body": "oi"}).status_code, 403)
        self.assertEqual(
            self.client.post(self.url("campaign_chat_delete", self.active, message.pk)).status_code, 403
        )
        self.assertNotContains(self.client.get(reverse("portal_list")), "Vamos de receita?")

    def test_only_the_author_changes_a_message_and_only_for_a_minute(self):
        message = self.message()
        edit = self.url("campaign_chat_edit", self.active, message.pk)
        self.client.force_login(self.creative.user)
        self.assertEqual(self.client.post(edit, {"body": "trocado"}).status_code, 403)

        self.client.force_login(self.owner.user)
        self.client.post(edit, {"body": "Vamos de bastidor?"})
        message.refresh_from_db()
        self.assertEqual(message.body, "Vamos de bastidor?")

        CampaignMessage.objects.filter(pk=message.pk).update(created_at=timezone.now() - dt.timedelta(seconds=61))
        self.client.post(edit, {"body": "tarde"})
        message.refresh_from_db()
        self.assertEqual(message.body, "Vamos de bastidor?")

    def test_a_deleted_message_is_kept_and_only_the_owner_can_ask_for_it(self):
        message = self.message("some daqui", author=self.creative)
        self.client.force_login(self.creative.user)
        self.client.post(self.url("campaign_chat_delete", self.active, message.pk))
        thread = self.url("campaign_chat_thread", self.active) + "?deleted=1"

        self.assertNotContains(self.client.get(thread), "some daqui")
        self.client.force_login(self.owner.user)
        self.assertContains(self.client.get(thread), "some daqui")
