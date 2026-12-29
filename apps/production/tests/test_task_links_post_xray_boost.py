"""Tasks linked to a post, an X-ray action or a boost (UXC-45, UXC-58, UXC-62, PRO-057; DLV-220).

A task can point at a post, which is shown on the post page. The post link is optional and only offers posts of
the task's own client. Deleting a post keeps its tasks (PRO-057, PROPOSAL, Claude's call): the link is cleared.
The admin answers 404 to anyone who is not platform staff (D-127, UXC-31).
"""

import datetime as dt

from django.db import models
from django.test import TestCase
from django.urls import reverse

from apps.boosts.models import Boost
from apps.clients.models import BrandXray, Client, XrayActionItem
from apps.core.actors import actor_for
from apps.core.testing import make_organization, make_owner
from apps.production.composition import build_content_service
from apps.production.domain.content import ContentFormat, VersionData
from apps.production.tests.post_data import PLANNED_FOR
from apps.tasks.models import Task
from apps.tasks.views import TaskForm

DUE = dt.date(2030, 5, 10)


class TaskLinksSetup(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.bakery = Client.objects.create(organization=self.agency, name="Padaria")
        self.clinic = Client.objects.create(organization=self.agency, name="Clínica")
        self.piece_id = build_content_service().create(
            actor_for(self.owner),
            client_id=self.bakery.pk,
            networks=["instagram"],
            assignee_ids=[self.owner.user_id],
            planned_for=PLANNED_FOR,
            title="Post da padaria",
            content_format=ContentFormat.FEED.value,
            version=VersionData(caption="Legenda", media_url=""),
        )
        self.client.force_login(self.owner.user)


class PostTaskTests(TaskLinksSetup):
    def test_a_task_can_be_linked_to_a_post_of_its_client(self):
        form = TaskForm(
            {"title": "Responder comentários", "client": self.bakery.pk, "owner": self.owner.user.pk,
             "due_date": DUE.isoformat(), "content": self.piece_id, "tag": "", "notes": ""},
            membership=self.owner,
        )

        self.assertTrue(form.is_valid(), form.errors)

    def test_a_post_of_another_client_is_refused(self):
        other = build_content_service().create(
            actor_for(self.owner),
            client_id=self.clinic.pk,
            networks=["instagram"],
            assignee_ids=[self.owner.user_id],
            planned_for=PLANNED_FOR,
            title="Post da clínica",
            content_format=ContentFormat.FEED.value,
            version=VersionData(caption="Legenda", media_url=""),
        )
        form = TaskForm(
            {"title": "Responder", "client": self.bakery.pk, "owner": self.owner.user.pk,
             "due_date": DUE.isoformat(), "content": other, "tag": "", "notes": ""},
            membership=self.owner,
        )

        self.assertFalse(form.is_valid())
        self.assertIn("content", form.errors)

    def test_the_task_form_is_prefilled_from_the_link(self):
        response = self.client.get(
            reverse("task_create"), {"client": self.bakery.pk, "content": self.piece_id}
        )

        self.assertEqual(response.context["form"].initial["content"], str(self.piece_id))
        self.assertEqual(response.context["form"].initial["client"], str(self.bakery.pk))

    def test_the_form_from_a_post_shows_only_what_the_task_is_for(self):
        # D-167: client and post are shown as text; no list of posts, boosts, X-ray actions, leads or clients.
        response = self.client.get(reverse("task_create"), {"content": self.piece_id})

        for name in ("client", "content", "boost", "xray_item", "lead"):
            self.assertNotContains(response, f'<select name="{name}"')
        self.assertContains(response, "Post da padaria")
        self.assertNotContains(response, "Where it belongs")

    def test_a_task_from_a_post_takes_the_posts_client_and_returns_to_the_post(self):
        response = self.client.post(reverse("task_create"), {
            "title": "Responder comentários", "owner": self.owner.user.pk, "due_date": DUE.isoformat(),
            "content": self.piece_id, "client": "", "tag": "", "notes": "",
        })

        self.assertRedirects(response, reverse("content_detail", args=[self.piece_id]))
        self.assertEqual(Task.objects.get().client, self.bakery)

    def test_a_task_with_no_link_still_lets_the_person_choose_the_client(self):
        response = self.client.get(reverse("task_create"))

        self.assertContains(response, '<select name="client"')

    def test_a_link_to_something_the_person_cannot_use_is_not_shown(self):
        response = self.client.get(reverse("task_create"), {"content": "00000000-0000-0000-0000-000000000009"})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["form"].linked_items, [])

    def test_the_post_page_lists_its_tasks_and_offers_a_new_one(self):
        Task.objects.create(
            organization=self.agency, client=self.bakery, title="Gravar bastidores",
            owner=self.owner.user, due_date=DUE, content_id=self.piece_id,
        )

        response = self.client.get(reverse("content_detail", args=[self.piece_id]))

        self.assertContains(response, "Gravar bastidores")
        self.assertContains(response, "Add task")

    def test_the_post_page_says_when_there_is_no_task(self):
        response = self.client.get(reverse("content_detail", args=[self.piece_id]))

        self.assertContains(response, "No task on this post yet.")

    def test_deleting_a_post_keeps_its_tasks_unlinked(self):
        field = Task._meta.get_field("content")

        self.assertEqual(field.remote_field.on_delete, models.SET_NULL)


class XrayActionTaskLinkTests(TaskLinksSetup):
    def test_each_xray_action_offers_a_task_for_its_client(self):
        xray = BrandXray.objects.get_or_create(client=self.bakery, defaults={"organization": self.agency})[0]
        item = XrayActionItem.objects.create(organization=self.agency, xray=xray, text="Publicar bastidores")

        response = self.client.get(reverse("brand_xray"), {"client": self.bakery.pk})

        self.assertContains(response, f"xray_item={item.pk}")


class BoostTaskTests(TaskLinksSetup):
    def test_the_boost_page_lists_its_tasks(self):
        boost = Boost.objects.create(organization=self.agency, client=self.bakery, date=DUE)
        Task.objects.create(
            organization=self.agency, client=self.bakery, title="Aprovar anúncio",
            owner=self.owner.user, due_date=DUE, boost=boost,
        )

        response = self.client.get(reverse("boosts_edit", args=[boost.pk]))

        self.assertContains(response, "Tasks for this boost")
        self.assertContains(response, "Aprovar anúncio")


class AdminGateTests(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)

    def test_anonymous_visitors_get_the_same_404_as_an_unknown_page(self):
        self.assertEqual(self.client.get("/admin/").status_code, 404)

    def test_a_non_staff_owner_gets_404(self):
        self.client.force_login(self.owner.user)

        self.assertEqual(self.client.get("/admin/").status_code, 404)

    def test_platform_staff_reach_the_admin(self):
        self.owner.user.is_staff = True
        self.owner.user.save(update_fields=["is_staff"])
        self.client.force_login(self.owner.user)

        self.assertNotEqual(self.client.get("/admin/").status_code, 404)
