"""Editing a client: the name and the client-approval setting, which can be turned off (CLI-010)."""

from django.test import TestCase
from django.urls import reverse

from apps.accounts.roles import Role
from apps.clients.models import Client
from apps.core.models import AuditEvent
from apps.core.testing import make_membership, make_organization, make_owner


class ClientEditTests(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.client_record = Client.objects.create(
            organization=self.agency, name="Padaria", client_approval_required=True
        )
        self.client.force_login(self.owner.user)

    def save(self, **data):
        payload = {"name": "Padaria", "client_approval_required": ""}  # an unchecked box posts nothing
        payload.update(data)
        return self.client.post(reverse("client_edit", args=[self.client_record.pk]), payload)

    def test_the_client_approval_can_be_turned_off(self):
        response = self.save(client_approval_required="")

        self.assertRedirects(response, reverse("client_detail", args=[self.client_record.pk]))
        self.client_record.refresh_from_db()
        self.assertFalse(self.client_record.client_approval_required)

    def test_the_client_approval_can_be_turned_back_on(self):
        self.save(client_approval_required="")
        self.save(client_approval_required="on")

        self.client_record.refresh_from_db()
        self.assertTrue(self.client_record.client_approval_required)

    def test_the_form_shows_the_current_setting(self):
        self.client_record.client_approval_required = False
        self.client_record.save()

        response = self.client.get(reverse("client_edit", args=[self.client_record.pk]))

        self.assertIs(response.context["form"]["client_approval_required"].value(), False)

    # CLI-011: name, contact and approval changes are audited with before and after values.
    def test_the_change_is_audited_with_the_old_and_new_value(self):
        self.save(client_approval_required="")

        event = AuditEvent.objects.get(action="client.updated")
        self.assertEqual(
            event.metadata["changes"]["client_approval_required"], {"from": True, "to": False}
        )

    # CLI-011: a client's name is unique within its organization.
    def test_a_name_already_used_in_the_organization_is_refused(self):
        Client.objects.create(organization=self.agency, name="Loja")

        response = self.save(name="Loja")

        self.assertContains(response, "A client with this name already exists.")
        self.client_record.refresh_from_db()
        self.assertEqual(self.client_record.name, "Padaria")

    def test_the_list_shows_an_edit_link_to_people_who_can_edit(self):
        response = self.client.get(reverse("client_list"))

        self.assertContains(response, reverse("client_edit", args=[self.client_record.pk]))

    def test_a_creative_sees_the_client_but_cannot_edit_it(self):
        creative = make_membership(self.agency, Role.CREATIVE)
        self.client.force_login(creative.user)

        edit_url = reverse("client_edit", args=[self.client_record.pk])
        self.assertNotContains(self.client.get(reverse("client_list")), edit_url)
        self.assertEqual(
            self.client.post(reverse("client_edit", args=[self.client_record.pk]), {"name": "X"}).status_code, 403
        )

    def test_a_client_of_another_organization_is_not_found(self):
        outsider = make_owner(make_organization("Outra"))
        self.client.force_login(outsider.user)

        response = self.client.get(reverse("client_edit", args=[self.client_record.pk]))

        self.assertEqual(response.status_code, 404)

    def test_a_creative_is_not_offered_the_new_client_button(self):
        creative = make_membership(self.agency, Role.CREATIVE)
        self.client.force_login(creative.user)

        self.assertNotContains(self.client.get(reverse("client_list")), reverse("client_create"))

    def test_the_owner_is_offered_the_new_client_button(self):
        self.assertContains(self.client.get(reverse("client_list")), reverse("client_create"))
