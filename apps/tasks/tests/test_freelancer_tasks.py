"""A freelancer works on their own tasks only (role matrix; D-72, G-20, D-188)."""

import datetime as dt

from django.test import TestCase
from django.urls import reverse

from apps.accounts.roles import Role
from apps.clients.models import Client, ClientAccess
from apps.core.testing import make_membership, make_organization, make_owner
from apps.tasks.models import Task
from apps.tasks.queries import visible_tasks


class FreelancerTaskTests(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.bakery = Client.objects.create(organization=self.agency, name="Padaria")
        self.freelancer = make_membership(self.agency, Role.FREELANCER, username="freela")
        self.creative = make_membership(self.agency, Role.CREATIVE, username="criativa")
        for member in (self.freelancer, self.creative):
            ClientAccess.objects.create(organization=self.agency, client=self.bakery, membership=member)
        self.given = self.task("Dada a mim", owner=self.freelancer.user)
        self.written = self.task("Escrita por mim", created_by=self.freelancer.user)
        self.other = self.task("De outra pessoa", owner=self.creative.user)
        self.nobody = self.task("De ninguém")

    def task(self, title, **fields):
        return Task.objects.create(
            organization=self.agency, client=self.bakery, title=title, due_date=dt.date(2026, 12, 20), **fields
        )

    def test_a_freelancer_sees_the_tasks_given_to_them_and_the_ones_they_wrote(self):
        self.assertEqual(set(visible_tasks(self.freelancer)), {self.given, self.written})

    def test_the_rest_of_the_team_still_sees_every_task_of_the_client(self):
        self.assertEqual(visible_tasks(self.creative).count(), 4)

    def test_the_calendar_and_the_direct_address_follow_the_same_rule(self):
        self.client.force_login(self.freelancer.user)
        page = self.client.get(reverse("content_calendar"), {"client": self.bakery.pk, "month": "2026-12"})

        self.assertContains(page, "Dada a mim")
        self.assertNotContains(page, "De outra pessoa")
        self.assertEqual(self.client.get(reverse("task_edit", args=[self.other.pk])).status_code, 404)

    def test_their_own_task_without_a_client_is_theirs_too(self):
        mine = Task.objects.create(
            organization=self.agency, title="Sem cliente", due_date=dt.date(2026, 12, 20), owner=self.freelancer.user
        )
        Task.objects.create(organization=self.agency, title="De ninguém", due_date=dt.date(2026, 12, 20))
        self.assertEqual(set(visible_tasks(self.freelancer)), {self.given, self.written, mine})
