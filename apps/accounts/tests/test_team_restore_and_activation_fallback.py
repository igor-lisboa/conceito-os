"""Team fixes (DLV-217): restore a removed person (D-124, UXC-25) and the email-failure fallback (D-125, UXC-33).

The activation link is a secret: it is shown to the owner once and is never written to the audit log.
"""

from unittest import mock

from django.core import mail
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.accounts import team
from apps.accounts.models import Membership
from apps.accounts.roles import Role
from apps.clients.models import Client, ClientAccess
from apps.core.audit import AuditEvent
from apps.core.exceptions import DomainError
from apps.core.testing import make_membership, make_organization, make_owner


class RestoreRemovedPersonTests(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.bakery = Client.objects.create(organization=self.agency, name="Padaria")
        self.manager = make_membership(self.agency, Role.ACCOUNT_MANAGER, username="ana-restore")
        ClientAccess.objects.create(organization=self.agency, client=self.bakery, membership=self.manager)
        team.remove_member(self.owner, self.manager)
        self.client.force_login(self.owner.user)

    def test_restore_gives_back_the_same_role_and_client_access(self):
        team.restore_member(self.owner, Membership.all_objects.get(pk=self.manager.pk))

        restored = Membership.objects.get(pk=self.manager.pk)
        self.assertEqual(restored.role, Role.ACCOUNT_MANAGER.value)
        self.assertTrue(ClientAccess.objects.filter(membership=restored, client=self.bakery).exists())

    def test_restore_is_audited(self):
        team.restore_member(self.owner, Membership.all_objects.get(pk=self.manager.pk))

        self.assertTrue(AuditEvent.objects.filter(action=team.MEMBER_RESTORED, entity_id=self.manager.pk).exists())

    def test_restore_does_not_bring_back_clients_archived_since_the_removal(self):
        self.bakery.archived_at = timezone.now()
        self.bakery.save(update_fields=["archived_at"])

        team.restore_member(self.owner, Membership.all_objects.get(pk=self.manager.pk))

        self.assertFalse(ClientAccess.objects.filter(membership_id=self.manager.pk, client=self.bakery).exists())

    def test_an_anonymized_person_cannot_be_restored(self):
        team.anonymize_member(self.owner, Membership.all_objects.get(pk=self.manager.pk))

        with self.assertRaises(DomainError):
            team.restore_member(self.owner, Membership.all_objects.get(pk=self.manager.pk))

    def test_a_person_with_access_cannot_be_restored(self):
        with self.assertRaises(DomainError):
            team.restore_member(self.owner, make_membership(self.agency, Role.CREATIVE, username="bia-active"))

    def test_the_view_restores_a_removed_person(self):
        response = self.client.post(reverse("team_restore", args=[self.manager.pk]))

        self.assertRedirects(response, reverse("team_list"))
        self.assertIsNone(Membership.all_objects.get(pk=self.manager.pk).deleted_at)

    def test_the_removal_asks_for_confirmation_on_the_team_page(self):
        other = make_membership(self.agency, Role.CREATIVE, username="bia-remove")
        response = self.client.get(reverse("team_list"))

        self.assertContains(response, f'action="{reverse("team_remove", args=[other.pk])}"')
        self.assertContains(response, 'data-confirm="')

    def test_a_creative_cannot_restore(self):
        creative = make_membership(self.agency, Role.CREATIVE, username="bia-noaccess")
        self.client.force_login(creative.user)

        response = self.client.post(reverse("team_restore", args=[self.manager.pk]))

        self.assertEqual(response.status_code, 403)
        self.assertIsNotNone(Membership.all_objects.get(pk=self.manager.pk).deleted_at)


class ActivationEmailFailureTests(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.client.force_login(self.owner.user)

    def test_a_failed_invitation_email_shows_an_error_and_the_link_once(self):
        with mock.patch("apps.accounts.activation.send_mail", side_effect=OSError("smtp down")):
            response = self.client.post(
                reverse("team_invite"), {"email": "nova@conceito.com.br", "role": Role.CREATIVE.value}
            )

        # The link is shown once: do not follow the redirect here, or the page would consume it first.
        self.assertRedirects(response, reverse("team_list"), fetch_redirect_response=False)
        page = self.client.get(reverse("team_list"))
        self.assertContains(page, "The activation email was not sent")
        self.assertContains(page, "/accounts/activate/")
        again = self.client.get(reverse("team_list"))
        self.assertNotContains(again, "The activation email was not sent")

    def test_the_link_is_never_written_to_the_audit_log(self):
        with mock.patch("apps.accounts.activation.send_mail", side_effect=OSError("smtp down")):
            self.client.post(reverse("team_invite"), {"email": "nova@conceito.com.br", "role": Role.CREATIVE.value})

        for event in AuditEvent.objects.all():
            self.assertNotIn("/accounts/activate/", str(event.metadata))

    def test_a_successful_invitation_sends_the_email_and_shows_no_link(self):
        response = self.client.post(
            reverse("team_invite"), {"email": "ok@conceito.com.br", "role": Role.CREATIVE.value}, follow=True
        )

        self.assertEqual(len(mail.outbox), 1)
        self.assertNotContains(response, "The activation email was not sent")
        self.assertContains(response, "Activation email sent.")

    def test_resend_with_a_failed_email_gives_the_link_too(self):
        waiting = make_membership(self.agency, Role.CREATIVE, username="waiting-person")
        waiting.user.set_unusable_password()
        waiting.user.save()
        with mock.patch("apps.accounts.activation.send_mail", side_effect=OSError("smtp down")):
            self.client.post(reverse("team_resend_activation", args=[waiting.pk]))

        page = self.client.get(reverse("team_list"))
        self.assertContains(page, "The activation email was not sent")
