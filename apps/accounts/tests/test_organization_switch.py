"""Switching organization (AUTH-013) and the client wall around it (SEC-017).

A person sees and switches only between the organizations they belong to. Another person's
membership answers 404, the same as an unknown id, so its existence is never revealed.
"""

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from apps.accounts.middleware import ACTIVE_MEMBERSHIP_SESSION_KEY
from apps.accounts.models import Membership, Organization, Role

User = get_user_model()


class OrganizationSwitchTests(TestCase):
    def setUp(self):
        self.ana = User.objects.create_user("ana", email="ana@example.com", password="pw-test-123")
        self.agency_a = Organization.objects.create(name="Agência A")
        self.agency_b = Organization.objects.create(name="Agência B")
        self.membership_a = Membership.objects.create(user=self.ana, organization=self.agency_a, role=Role.OWNER)
        self.membership_b = Membership.objects.create(user=self.ana, organization=self.agency_b, role=Role.CREATIVE)
        self.client.force_login(self.ana)

    def _switch(self, membership_id, **extra):
        return self.client.post(reverse("organization_switch"), {"membership": str(membership_id), **extra})

    def test_switching_changes_the_working_organization_on_the_next_request(self):
        self.assertEqual(self.client.get(reverse("home")).wsgi_request.membership, self.membership_a)

        response = self._switch(self.membership_b.pk)

        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.client.get(reverse("home")).wsgi_request.membership, self.membership_b)

    def test_switch_returns_to_a_safe_next_page(self):
        response = self._switch(self.membership_b.pk, next="/clients/")
        self.assertRedirects(response, "/clients/", fetch_redirect_response=False)

    def test_switch_ignores_an_external_next_address(self):
        response = self._switch(self.membership_b.pk, next="https://example.com/phish")
        self.assertRedirects(response, reverse("home"), fetch_redirect_response=False)

    def test_another_persons_membership_is_not_found_and_changes_nothing(self):
        bruno = User.objects.create_user("bruno", email="bruno@example.com", password="pw-test-123")
        foreign = Membership.objects.create(
            user=bruno, organization=Organization.objects.create(name="Outra"), role=Role.OWNER
        )

        response = self._switch(foreign.pk)

        self.assertEqual(response.status_code, 404)
        self.assertEqual(self.client.get(reverse("home")).wsgi_request.membership, self.membership_a)

    def test_unknown_or_malformed_id_is_not_found(self):
        self.assertEqual(self._switch("not-a-uuid").status_code, 404)
        self.assertEqual(self._switch("00000000-0000-0000-0000-000000000000").status_code, 404)

    def test_switch_only_accepts_post(self):
        self.assertEqual(self.client.get(reverse("organization_switch")).status_code, 405)

    def test_anonymous_person_is_sent_to_sign_in(self):
        self.client.logout()
        response = self._switch(self.membership_b.pk)
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("login"), response["Location"])

    def test_session_stores_the_membership_as_text(self):
        self._switch(self.membership_b.pk)
        self.assertEqual(self.client.session[ACTIVE_MEMBERSHIP_SESSION_KEY], str(self.membership_b.pk))

    def test_switcher_is_shown_only_to_people_in_several_organizations(self):
        self.assertContains(self.client.get(reverse("home")), 'class="org-switcher')

        solo = User.objects.create_user("solo", email="solo@example.com", password="pw-test-123")
        Membership.objects.create(user=solo, organization=Organization.objects.create(name="Só"), role=Role.OWNER)
        self.client.force_login(solo)
        self.assertNotContains(self.client.get(reverse("home")), 'class="org-switcher')

    def test_switcher_lists_only_the_persons_own_organizations(self):
        bruno = User.objects.create_user("bruno", email="bruno@example.com", password="pw-test-123")
        Organization.objects.create(name="Agência Secreta")
        Membership.objects.create(
            user=bruno, organization=Organization.objects.get(name="Agência Secreta"), role=Role.OWNER
        )
        content = self.client.get(reverse("home")).content.decode()
        self.assertIn("Agência A", content)
        self.assertIn("Agência B", content)
        self.assertNotIn("Agência Secreta", content)
