"""Every admin action goes back to the page it came from and says it was done (AUTH-023)."""

from django.contrib.messages import constants, get_messages
from django.test import TestCase
from django.urls import reverse

from apps.core.testing import make_membership, make_organization, make_owner

from ..roles import Role


class AdminActionConfirmationTests(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.person = make_membership(self.agency, Role.CREATIVE, username="ana")
        self.client.force_login(self.owner.user)

    def assert_confirmed(self, name, data=None, *, args=(), back="team_list"):
        with self.subTest(action=name):
            response = self.client.post(reverse(name, args=args), data or {})
            self.assertRedirects(response, reverse(back))
            levels = [message.level for message in get_messages(response.wsgi_request)]
            self.assertTrue(levels, "the page says nothing")
            self.assertEqual(set(levels), {constants.SUCCESS})

    def test_team_actions_return_to_the_team_page_with_a_confirmation(self):
        person = [self.person.pk]
        self.assert_confirmed("team_invite", {"email": "nova@example.test", "role": Role.CREATIVE.value})
        self.assert_confirmed("team_edit", {"role": Role.FREELANCER.value}, args=person)
        self.assert_confirmed("team_remove", args=person)
        self.assert_confirmed("team_restore", args=person)
        self.assert_confirmed("team_remove", args=person)
        self.assert_confirmed("team_anonymize", args=person)

    def test_the_company_settings_return_to_the_settings_page(self):
        self.assert_confirmed(
            "organization_settings",
            {"name": "Conceito Co", "timezone": "America/Fortaleza", "task_reminder_days": "3", "currencies": ["BRL"]},
            back="organization_settings",
        )
