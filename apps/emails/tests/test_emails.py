"""Every email is kept, can be sent again, and says when it was opened (NTF-017 to NTF-022)."""

import re

from django.contrib.auth import get_user_model
from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse

from apps.accounts import activation, team
from apps.accounts.models import Membership
from apps.accounts.roles import Role
from apps.core.data_export import export_own_data
from apps.core.models import AuditEvent
from apps.core.testing import broken_mail_server, make_membership, make_organization, make_owner
from apps.emails.models import Email, EmailAttempt, EmailOpen
from apps.emails.services import SECRET_MARK, send_email
from apps.emails.views import MAX_OPENS_KEPT

PIXEL = re.compile(r'<img src="http://testserver(/mail/[0-9a-f-]{36}/v\.png)"')


@override_settings(SITE_URL="http://testserver")
class EmailCase(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.admin = get_user_model().objects.create_superuser("admin", "admin@example.com", "x")

    def send(self, **changes):
        send_email(**{
            "kind": "mention", "to": self.owner.user.email, "recipient": self.owner.user, "organization": self.agency,
            "subject": "MídiaOS: <b>Ana</b>", "text": "Ana & Bia\n\nhttp://testserver/content/\n\n-- MídiaOS",
            "language": "pt-br", **changes})
        return Email.objects.first()

    def invited(self):
        person = make_membership(self.agency, Role.CREATIVE, username="nova")
        person.user.set_unusable_password()
        person.user.save()
        mail.outbox.clear()
        activation.send_activation_email(person.user, self.agency)
        return person.user, Email.objects.get(kind="activation")


class RecordTests(EmailCase):
    def test_an_email_is_kept_with_its_company_subject_and_html(self):
        email = self.send()
        self.assertEqual((email.status, email.organization, email.to), ("sent", self.agency, self.owner.user.email))
        self.assertIn("Ana &amp; Bia", email.html)
        self.assertIn('<a href="http://testserver/content/"', email.html)
        self.assertNotIn("<b>Ana</b>", email.html)
        self.assertEqual(mail.outbox[-1].body, email.text)

    def test_a_failure_is_kept_with_its_reason(self):
        with broken_mail_server(), self.assertLogs("apps.emails.services", level="ERROR"):
            email = self.send()
        self.assertEqual(email.status, "failed")
        self.assertIn("smtp down", email.attempts.get().error)

    def test_the_personal_link_is_sent_and_never_stored(self):
        user, email = self.invited()
        link = re.search(r"http://testserver/accounts/activate/\S+", mail.outbox[-1].body)[0]
        self.assertIn(link, mail.outbox[-1].alternatives[0][0])
        self.assertNotIn("/activate/", email.text + email.html)
        self.assertIn(SECRET_MARK, email.text)

    def test_the_new_password_email_is_kept_without_its_link(self):
        self.client.post(reverse("password_reset"), {"email": self.owner.user.email})
        email = Email.objects.get(kind="password_reset")
        self.assertEqual(email.organization, self.agency)
        self.assertNotIn("/password/reset/", email.text + email.html)
        path = re.search(r"http://testserver(/accounts/password/reset/\S+)", mail.outbox[-1].body)[1]
        self.assertEqual(self.client.get(path, follow=True).context["validlink"], True)

    def test_a_company_name_is_written_as_it_is(self):
        self.agency.name = "Luz & Cia"
        self.agency.save()
        self.invited()
        self.assertIn("Luz & Cia", mail.outbox[-1].subject)
        self.assertIn("Luz & Cia", mail.outbox[-1].body)


class ResendTests(EmailCase):
    def resend(self, email):
        return self.client.post(reverse("email_resend", args=[email.pk]), follow=True)

    def test_a_failed_email_is_tried_again_and_the_history_stays(self):
        with broken_mail_server(), self.assertLogs("apps.emails.services", level="ERROR"):
            email = self.send()
        self.client.force_login(self.admin)
        self.assertContains(self.resend(email), "Email sent again.")
        email.refresh_from_db()
        self.assertEqual(email.status, "sent")
        self.assertEqual([a.worked for a in email.attempts.all()], [True, False])
        self.assertEqual(email.attempts.first().asked_by, self.admin)
        self.assertTrue(AuditEvent.objects.filter(action="email.resent", organization=self.agency).exists())

    def test_an_email_that_was_sent_can_be_sent_again(self):
        email = self.send()
        self.client.force_login(self.admin)
        self.resend(email)
        self.assertEqual([m.subject for m in mail.outbox[-2:]], [email.subject] * 2)
        self.assertEqual(Email.objects.filter(kind="mention").count(), 1)

    def test_an_invitation_goes_again_with_a_link_that_works(self):
        user, email = self.invited()
        self.client.force_login(self.admin)
        self.resend(email)
        link = re.search(r"/accounts/activate/([^/]+)/([^/\s]+)/", mail.outbox[-1].body)
        self.assertEqual(activation.user_for_link(*link.groups()), user)

    def test_an_invitation_already_used_or_for_another_address_is_refused(self):
        user, email = self.invited()
        self.client.force_login(self.admin)
        user.email = "outra@example.com"
        user.save()
        self.assertContains(self.resend(email), "Nothing was sent.")
        user.email = email.to
        user.set_password("Senha-Forte-2026!")
        user.save()
        self.assertContains(self.resend(email), "Nothing was sent.")
        self.assertEqual(email.attempts.count(), 1)


class AccessTests(EmailCase):
    def test_only_the_platform_administrator_sees_emails(self):
        email = self.send()
        pages = [reverse("email_list"), reverse("email_detail", args=[email.pk])]
        for page in pages:
            self.assertEqual(self.client.get(page).status_code, 302)
        for role in Role:
            self.client.force_login(make_membership(self.agency, role.value).user)
            for page in pages:
                self.assertEqual(self.client.get(page).status_code, 403, role)
            self.assertEqual(self.client.post(reverse("email_resend", args=[email.pk])).status_code, 403, role)
        self.assertEqual(EmailAttempt.objects.filter(email=email).count(), 1)

    def test_the_menu_shows_the_page_to_the_administrator_only(self):
        self.client.force_login(self.owner.user)
        self.assertNotContains(self.client.get(reverse("account")), reverse("email_list"))
        self.client.force_login(self.admin)
        self.assertContains(self.client.get(reverse("account")), reverse("email_list"))

    def test_the_list_filters(self):
        sent = self.send()
        with broken_mail_server(), self.assertLogs("apps.emails.services", level="ERROR"):
            failed = self.send(subject="Outro", organization=None)
        self.client.force_login(self.admin)

        def found(**query):
            page = self.client.get(reverse("email_list"), query)
            return {e.pk for e in page.context["emails"]} & {sent.pk, failed.pk}

        self.assertEqual(found(), {sent.pk, failed.pk})
        self.assertEqual(found(status="failed"), {failed.pk})
        self.assertEqual(found(company=self.agency.pk), {sent.pk})
        self.assertEqual(found(search="outro"), {failed.pk})
        self.client.get(reverse("email_image", args=[sent.pk]))
        self.assertEqual(found(opened="yes"), {sent.pk})
        self.assertEqual(found(opened="no"), {failed.pk})

    def test_the_page_shows_the_email_locked_and_leaves_a_trace(self):
        _user, email = self.invited()
        self.client.force_login(self.admin)
        page = self.client.get(reverse("email_detail", args=[email.pk]))
        self.assertContains(page, 'sandbox=""')
        self.assertContains(page, "[personal link, not stored]")
        self.assertNotContains(page, SECRET_MARK)
        self.assertNotContains(page, "v.png")  # reading it here is not an opening
        self.assertTrue(AuditEvent.objects.filter(action="email.viewed", entity_id=email.pk).exists())


    def test_the_way_back_and_the_resend_keep_the_filters_of_the_list(self):
        email = self.send()
        self.client.force_login(self.admin)
        page = self.client.get(reverse("email_detail", args=[email.pk]) + "?status=sent&page=1&opens=1")
        self.assertContains(page, f'href="{reverse("email_list")}?status=sent&amp;page=1"')
        again = self.client.post(reverse("email_resend", args=[email.pk]) + "?status=sent")
        self.assertRedirects(again, reverse("email_detail", args=[email.pk]) + "?status=sent")

    def test_a_link_of_the_preview_cannot_replace_the_page(self):  # NTF-020
        email = self.send()
        self.client.force_login(self.admin)
        page = self.client.get(reverse("email_detail", args=[email.pk]))
        self.assertContains(page, "&lt;head&gt;&lt;base target=&quot;_blank&quot;&gt;")


class OpeningTests(EmailCase):
    def test_each_request_for_the_image_is_an_opening(self):
        email = self.send()
        path = PIXEL.search(mail.outbox[-1].alternatives[0][0])[1]
        for _time in range(2):
            image = self.client.get(path, HTTP_USER_AGENT="Outlook", HTTP_X_FORWARDED_FOR="203.0.113.7, 10.0.0.1",
                                    HTTP_COOKIE="a=secret", HTTP_X_VERCEL_OIDC_TOKEN="secret")
        self.assertEqual((image.status_code, image["Content-Type"]), (200, "image/png"))
        self.assertIn("no-store", image["Cache-Control"])
        self.assertEqual(email.opens.count(), 2)
        opened = email.opens.first()
        self.assertEqual((opened.address, opened.device), ("203.0.113.7", "Outlook"))
        self.assertNotIn("secret", str(opened.headers))

    def test_an_unknown_email_gets_the_same_image_and_nothing_is_kept(self):
        known = self.client.get(reverse("email_image", args=[self.send().pk]))
        unknown = self.client.get(reverse("email_image", args=[self.agency.pk]))
        self.assertEqual((unknown.status_code, unknown.content), (known.status_code, known.content))
        self.assertEqual(EmailOpen.objects.count(), 1)

    def test_one_email_cannot_fill_the_table(self):
        email = self.send()
        EmailOpen.objects.bulk_create(EmailOpen(email=email) for _n in range(MAX_OPENS_KEPT))
        self.client.get(reverse("email_image", args=[email.pk]))
        self.assertEqual(email.opens.count(), MAX_OPENS_KEPT)

    def test_an_opening_through_a_mail_service_says_so(self):
        self.assertTrue(EmailOpen(device="Mozilla/5.0 (via ggpht.com GoogleImageProxy)").by_mail_service)
        self.assertFalse(EmailOpen(device="Mozilla/5.0 (iPhone)").by_mail_service)


class PersonalDataTests(EmailCase):
    def test_anonymizing_a_person_empties_their_emails(self):
        person = make_membership(self.agency, Role.CREATIVE, username="saiu")
        email = self.send(to=person.user.email, recipient=person.user)
        self.client.get(reverse("email_image", args=[email.pk]), HTTP_USER_AGENT="Outlook")
        team.remove_member(self.owner, person)
        team.anonymize_member(self.owner, Membership.all_objects.get(pk=person.pk))
        email.refresh_from_db()
        self.assertEqual((email.subject, email.text, email.html), ("", "", ""))
        self.assertNotIn("saiu", email.to)
        opened = email.opens.get()
        self.assertEqual((opened.address, opened.device, opened.headers), ("", "", {}))
        self.client.force_login(self.admin)
        self.assertContains(self.client.get(reverse("email_detail", args=[email.pk])), "The text was removed")
        self.client.post(reverse("email_resend", args=[email.pk]))
        self.assertEqual(email.attempts.count(), 1)

    def test_a_persons_copy_of_their_data_has_their_emails(self):
        email = self.send()
        self.client.get(reverse("email_image", args=[email.pk]))
        data = export_own_data(self.owner.user, self.owner)
        self.assertIn("mention", [row["kind"] for row in data["emails_received"]])
        self.assertEqual(len(data["emails_opened"]), 1)
