"""Task dates and links (D-134, CAL-021, UXC-42, UXC-45, UXC-58, UXC-59; DLV-220).

A task has an expected date (required) and an optional deadline that is not before it. A task can belong to a
boost or to an X-ray action of its own client. The X-ray page lists the tasks of its action plan, only the ones
the person can see.
"""

import datetime as dt

from django.test import TestCase
from django.urls import reverse

from apps.accounts.roles import Role
from apps.boosts.models import Boost
from apps.clients.models import BrandXray, Client, XrayActionItem
from apps.core.testing import make_membership, make_organization, make_owner
from apps.tasks.models import Task
from apps.tasks.views import TaskForm

EXPECTED = dt.date(2030, 5, 10)


def xray_of(agency, client):
    return BrandXray.objects.get_or_create(client=client, defaults={"organization": agency})[0]


class TaskDateRuleTests(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.bakery = Client.objects.create(organization=self.agency, name="Padaria")
        self.clinic = Client.objects.create(organization=self.agency, name="Clínica")

    def form(self, **overrides):
        data = {
            "title": "Gravar reels", "client": self.bakery.pk, "owner": self.owner.user.pk,
            "due_date": EXPECTED.isoformat(), "tag": "", "notes": "",
        }
        data.update(overrides)
        return TaskForm(data, membership=self.owner)

    def test_a_deadline_on_the_expected_date_or_after_is_accepted(self):
        self.assertTrue(self.form(deadline=EXPECTED.isoformat()).is_valid())
        self.assertTrue(self.form(deadline="2030-05-20").is_valid())

    def test_a_deadline_before_the_expected_date_is_refused(self):
        form = self.form(deadline="2030-05-01")

        self.assertFalse(form.is_valid())
        self.assertIn("deadline", form.errors)

    def test_the_deadline_is_optional(self):
        self.assertTrue(self.form(deadline="").is_valid())

    def test_a_boost_of_the_same_client_is_accepted(self):
        boost = Boost.objects.create(organization=self.agency, client=self.bakery, date=EXPECTED)
        self.assertTrue(self.form(boost=boost.pk).is_valid())

    def test_a_boost_of_another_client_is_refused(self):
        boost = Boost.objects.create(organization=self.agency, client=self.clinic, date=EXPECTED)
        form = self.form(boost=boost.pk)

        self.assertFalse(form.is_valid())
        self.assertIn("boost", form.errors)

    def test_an_xray_action_of_another_client_is_refused(self):
        item = XrayActionItem.objects.create(
            organization=self.agency, xray=xray_of(self.agency, self.clinic), text="Ação da clínica"
        )
        form = self.form(xray_item=item.pk)

        self.assertFalse(form.is_valid())
        self.assertIn("xray_item", form.errors)

    def test_the_new_fields_are_saved_on_the_task(self):
        boost = Boost.objects.create(organization=self.agency, client=self.bakery, date=EXPECTED)
        form = self.form(deadline="2030-05-20", boost=boost.pk)
        self.assertTrue(form.is_valid(), form.errors)

        form.instance.organization = self.agency
        task = form.save()

        task.refresh_from_db()
        self.assertEqual(task.deadline, dt.date(2030, 5, 20))
        self.assertEqual(task.boost_id, boost.pk)


class XrayTaskHistoryTests(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.bakery = Client.objects.create(organization=self.agency, name="Padaria")
        self.item = XrayActionItem.objects.create(
            organization=self.agency, xray=xray_of(self.agency, self.bakery), text="Publicar bastidores"
        )
        Task.objects.create(
            organization=self.agency, client=self.bakery, title="Filmar bastidores",
            owner=self.owner.user, due_date=EXPECTED, xray_item=self.item,
        )
        self.client.force_login(self.owner.user)

    def test_the_xray_page_lists_the_tasks_of_its_action_plan(self):
        response = self.client.get(reverse("brand_xray"), {"client": self.bakery.pk})

        self.assertContains(response, "Task history")
        self.assertContains(response, "Filmar bastidores")
        self.assertContains(response, "Publicar bastidores")

    def test_a_person_without_access_to_the_client_does_not_see_its_tasks(self):
        outsider = make_membership(self.agency, Role.ACCOUNT_MANAGER, username="sem-padaria")
        self.client.force_login(outsider.user)

        response = self.client.get(reverse("brand_xray"), {"client": self.bakery.pk})

        self.assertNotContains(response, "Filmar bastidores", status_code=404)
