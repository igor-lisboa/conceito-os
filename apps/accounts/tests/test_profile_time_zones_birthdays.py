"""Profile fields, time zones and birthdays (D-76, D-86, D-87, D-89; AUTH-037 to AUTH-047)."""

from datetime import date
from types import SimpleNamespace
from zoneinfo import ZoneInfo

from django.test import RequestFactory, TestCase
from django.urls import reverse
from django.utils import timezone

from apps.accounts.middleware import OrganizationTimezoneMiddleware, viewer_zone_name
from apps.accounts.profile import can_see_birthdays, is_birthday, validate_birthday
from apps.accounts.roles import Role
from apps.accounts.templatetags.birthdays import birthday_marker, user_birthday_marker
from apps.core.testing import make_membership, make_organization
from apps.core.timezones import is_known_zone, zone_choices

PASSWORD = "senha-de-teste-123"
SAO_PAULO = ZoneInfo("America/Sao_Paulo")


def today_in_sao_paulo():
    return timezone.localtime(timezone.now(), SAO_PAULO).date()


class TimeZoneListTests(TestCase):
    """AUTH-047: the full IANA list, Brazil first, with offsets; unknown values are refused."""

    def test_brazil_comes_first_with_its_friendly_names(self):
        choices = zone_choices()

        self.assertEqual(choices[0][0], "America/Sao_Paulo")
        self.assertIn("Brasília", choices[0][1])
        self.assertIn("UTC−03:00", choices[0][1])

    def test_the_full_region_list_is_offered_not_eight_entries(self):
        self.assertGreater(len(zone_choices()), 400)
        self.assertTrue(is_known_zone("Europe/Lisbon"))
        self.assertTrue(is_known_zone("Asia/Tokyo"))

    def test_fixed_offset_and_legacy_names_are_left_out(self):
        names = [name for name, _label in zone_choices()]

        self.assertFalse(any(name.startswith("Etc/") for name in names))
        self.assertFalse(is_known_zone("Mars/Olympus"))


class PersonalTimeZoneTests(TestCase):
    """AUTH-045, AUTH-046: a person may set their own zone; it wins over the company's."""

    def setUp(self):
        self.agency = make_organization()  # company zone: America/Sao_Paulo
        self.membership = make_membership(self.agency, Role.CREATIVE, username="ana-tz")
        self.user = self.membership.user
        self.user.set_password(PASSWORD)
        self.user.save()
        self.client.force_login(self.user)

    def test_a_person_saves_their_own_time_zone(self):
        response = self.client.post(
            reverse("account"),
            {
                "section": "profile",
                "first_name": "Ana",
                "last_name": "Lima",
                "email": self.user.email,
                "timezone": "America/Manaus",
            },
        )

        self.assertEqual(response.status_code, 302)
        self.user.refresh_from_db()
        self.assertEqual(self.user.timezone, "America/Manaus")

    def test_an_unknown_zone_is_refused_and_nothing_changes(self):
        self.client.post(
            reverse("account"),
            {
                "section": "profile",
                "first_name": "Ana",
                "last_name": "Lima",
                "email": self.user.email,
                "timezone": "Mars/Olympus",
            },
        )

        self.user.refresh_from_db()
        self.assertEqual(self.user.timezone, "")

    def test_the_viewer_zone_is_the_persons_own_when_set_else_the_company_s(self):
        self.assertEqual(viewer_zone_name(self.user, self.membership), "America/Sao_Paulo")
        self.user.timezone = "Asia/Tokyo"
        self.assertEqual(viewer_zone_name(self.user, self.membership), "Asia/Tokyo")

    def test_pages_use_the_persons_zone(self):
        self.user.timezone = "America/Manaus"
        request = RequestFactory().get("/")
        request.user = self.user
        request.membership = self.membership
        seen = {}

        def view(_request):
            seen["zone"] = timezone.get_current_timezone_name()

        OrganizationTimezoneMiddleware(view)(request)

        self.assertEqual(seen["zone"], "America/Manaus")


class MembershipProfileTests(TestCase):
    """AUTH-037, AUTH-038: job title, birthday (day and month), phone and notes; phone and birthday optional."""

    def setUp(self):
        self.agency = make_organization()
        self.membership = make_membership(self.agency, Role.CREATIVE, username="bia-profile")
        self.user = self.membership.user
        self.user.set_password(PASSWORD)
        self.user.save()
        self.client.force_login(self.user)

    def test_a_client_person_types_the_job_title(self):  # AUTH-038
        person = make_membership(self.agency, Role.CLIENT, username="cliente-cargo")
        self.client.force_login(person.user)

        self.assertNotContains(self.client.get(reverse("account")), "job_title_choice")
        self.post_profile(job_title_other="Dona da padaria")

        person.refresh_from_db()
        self.assertEqual(person.job_title, "Dona da padaria")

    def post_profile(self, **overrides):
        data = {
            "section": "membership",
            "job_title_choice": "designer",
            "job_title_other": "",
            "birthday_day": "3",
            "birthday_month": "5",
            "phone_0": "55",  # country selector (UXC-35)
            "phone_1": "21 99999-0000",
            "responsibilities": "Covers social posts",
            "notes": "",
        }
        data.update(overrides)
        return self.client.post(reverse("account"), data)

    def test_the_person_saves_their_profile_in_this_company(self):
        response = self.post_profile()

        self.assertEqual(response.status_code, 302)
        self.membership.refresh_from_db()
        self.assertEqual(self.membership.job_title, "designer")
        self.assertEqual((self.membership.birthday_day, self.membership.birthday_month), (3, 5))
        self.assertEqual(self.membership.phone, "+55 21 99999-0000")

    def test_other_job_title_needs_text(self):
        response = self.post_profile(job_title_choice="other", job_title_other="")

        self.assertEqual(response.status_code, 400)

    def test_a_day_that_does_not_exist_is_refused(self):
        response = self.post_profile(birthday_day="31", birthday_month="2")

        self.assertEqual(response.status_code, 400)

    def test_a_birthday_needs_both_day_and_month(self):
        response = self.post_profile(birthday_day="3", birthday_month="")

        self.assertEqual(response.status_code, 400)

    def test_phone_and_birthday_are_optional(self):
        response = self.post_profile(birthday_day="", birthday_month="", phone_1="")

        self.assertEqual(response.status_code, 302)

    def test_client_people_have_no_responsibilities_field(self):
        client_membership = make_membership(self.agency, Role.CLIENT, username="cliente-profile")
        client_user = client_membership.user
        client_user.set_password(PASSWORD)
        client_user.save()
        self.client.force_login(client_user)

        response = self.client.get(reverse("account"))

        self.assertNotContains(response, 'name="responsibilities"')


class BirthdayRuleTests(TestCase):
    """AUTH-043, AUTH-044: the birthday rules, and who sees the marker."""

    def setUp(self):
        self.agency = make_organization()

    def test_a_birthday_matches_only_its_own_day_and_month(self):
        member = make_membership(self.agency, Role.CREATIVE, username="aniv-dia")
        member.birthday_day, member.birthday_month = 15, 12

        self.assertTrue(is_birthday(member, date(2026, 12, 15)))
        self.assertFalse(is_birthday(member, date(2026, 12, 16)))

    def test_a_29_february_birthday_is_celebrated_on_1_march_in_a_common_year(self):
        member = make_membership(self.agency, Role.CREATIVE, username="aniv-29")
        member.birthday_day, member.birthday_month = 29, 2

        self.assertTrue(is_birthday(member, date(2027, 3, 1)))
        self.assertTrue(is_birthday(member, date(2028, 2, 29)))
        self.assertFalse(is_birthday(member, date(2027, 3, 2)))

    def test_no_birthday_means_no_celebration(self):
        member = make_membership(self.agency, Role.CREATIVE, username="aniv-vazio")

        self.assertFalse(is_birthday(member, date(2026, 12, 15)))

    def test_validate_birthday_rejects_impossible_dates(self):
        self.assertEqual(validate_birthday(31, 4), "invalid")
        self.assertIsNone(validate_birthday(29, 2))
        self.assertEqual(validate_birthday(None, 4), "incomplete")

    def test_client_people_never_see_birthdays(self):
        self.assertFalse(can_see_birthdays(SimpleNamespace(role=Role.CLIENT)))
        self.assertTrue(can_see_birthdays(SimpleNamespace(role=Role.CREATIVE)))


class BirthdayPageTests(TestCase):
    """AUTH-043: the person sees the celebration on their birthday; AUTH-044: others see a cake."""

    def setUp(self):
        self.agency = make_organization()
        self.membership = make_membership(self.agency, Role.CREATIVE, username="aniversariante")
        self.user = self.membership.user
        self.user.set_password(PASSWORD)
        self.user.save()
        self.client.force_login(self.user)

    def set_birthday_to_today(self, membership):
        today = today_in_sao_paulo()
        membership.birthday_day, membership.birthday_month = today.day, today.month
        membership.save()

    def test_the_person_sees_the_celebration_on_their_birthday(self):
        self.set_birthday_to_today(self.membership)

        response = self.client.get(reverse("account"))

        self.assertContains(response, "birthday-celebration")
        self.assertContains(response, "Stop for today")

    def test_no_celebration_on_other_days(self):
        response = self.client.get(reverse("account"))

        self.assertNotContains(response, "birthday-celebration")

    def test_the_team_sees_a_cake_after_a_colleague_s_name(self):
        owner = make_membership(self.agency, Role.OWNER, username="dona")
        owner.user.set_password(PASSWORD)
        owner.user.save()
        self.set_birthday_to_today(self.membership)
        self.client.force_login(owner.user)

        response = self.client.get(reverse("team_list"))

        self.assertContains(response, "birthday-marker")

    def test_a_client_viewer_gets_no_cake_for_team_birthdays(self):
        self.set_birthday_to_today(self.membership)
        viewer = SimpleNamespace(role=Role.CLIENT)
        context = {"request": SimpleNamespace(membership=viewer)}

        self.assertEqual(birthday_marker(context, self.membership), "")

    def test_the_marker_appears_for_a_team_viewer(self):
        self.set_birthday_to_today(self.membership)
        viewer = SimpleNamespace(role=Role.OWNER)
        context = {"request": SimpleNamespace(membership=viewer)}

        self.assertIn("🎂", birthday_marker(context, self.membership))


class CompanyDayTests(TestCase):
    """G-40, AUTH-046: due-today and month boundaries follow the company's zone, not the person's."""

    def test_company_today_uses_the_company_zone(self):
        from apps.core.timezones import company_today

        agency = make_organization()
        agency.timezone = "Pacific/Kiritimati"  # UTC+14: a different calendar day from UTC for most of the day
        expected = timezone.now().astimezone(ZoneInfo("Pacific/Kiritimati")).date()

        self.assertEqual(company_today(agency), expected)

    def test_a_person_in_another_zone_does_not_move_the_company_day(self):
        from apps.core.timezones import company_today

        agency = make_organization()  # America/Sao_Paulo
        membership = make_membership(agency, Role.CREATIVE, username="dia-empresa")
        membership.user.timezone = "Pacific/Kiritimati"

        self.assertEqual(company_today(agency), timezone.now().astimezone(SAO_PAULO).date())


class OwnerEditsProfileTests(TestCase):
    """AUTH-039: the owner edits a person's profile; other roles cannot; client people never see team phones."""

    def setUp(self):
        self.agency = make_organization()
        self.owner = make_membership(self.agency, Role.OWNER, username="dona-perfil")
        self.owner.user.set_password(PASSWORD)
        self.owner.user.save()
        self.target = make_membership(self.agency, Role.CREATIVE, username="alvo-perfil")
        self.target.phone = "+55 11 90000-0000"
        self.target.save()

    def test_the_owner_opens_and_saves_another_person_s_profile(self):
        self.client.force_login(self.owner.user)
        url = reverse("team_profile", args=[self.target.pk])

        self.assertEqual(self.client.get(url).status_code, 200)
        response = self.client.post(
            url,
            {"job_title_choice": "videomaker", "job_title_other": "", "birthday_day": "9", "birthday_month": "9",
             "phone_0": "55", "phone_1": "11 98888-7777", "responsibilities": "Reels", "notes": ""},
        )

        self.assertEqual(response.status_code, 302)
        self.target.refresh_from_db()
        self.assertEqual(self.target.job_title, "videomaker")
        self.assertEqual(self.target.phone, "+55 11 98888-7777")

    def test_a_creative_cannot_edit_someone_else_s_profile(self):
        creative = make_membership(self.agency, Role.CREATIVE, username="criativa-perfil")
        creative.user.set_password(PASSWORD)
        creative.user.save()
        self.client.force_login(creative.user)

        response = self.client.get(reverse("team_profile", args=[self.target.pk]))

        self.assertEqual(response.status_code, 403)

    def test_the_owner_cannot_reach_a_person_of_another_company(self):
        other = make_membership(make_organization("Outra"), Role.CREATIVE, username="outra-perfil")
        self.client.force_login(self.owner.user)

        response = self.client.get(reverse("team_profile", args=[other.pk]))

        self.assertEqual(response.status_code, 404)

    def test_the_time_zone_field_is_the_searchable_picker_with_browser_suggestion(self):
        # Igor, 2026-12-28: the time zone is the same searchable component as the country picker.
        self.client.force_login(self.target.user)

        response = self.client.get(reverse("account"))

        self.assertContains(response, "data-country-picker")
        self.assertContains(response, "data-suggest-browser")


class OwnerBirthdayMarkerTests(TestCase):
    """AUTH-044: the marker also shows for a person shown by login (task owner, board assignee)."""

    def test_a_task_owner_s_birthday_shows_the_cake_to_a_team_viewer(self):
        agency = make_organization()
        viewer = make_membership(agency, Role.OWNER, username="ver-bolo")
        owner = make_membership(agency, Role.CREATIVE, username="dono-bolo")
        today = today_in_sao_paulo()
        owner.birthday_day, owner.birthday_month = today.day, today.month
        owner.save()
        context = {"request": SimpleNamespace(membership=viewer)}

        self.assertIn("🎂", user_birthday_marker(context, owner.user))

    def test_no_user_means_no_marker(self):
        viewer = SimpleNamespace(role=Role.OWNER, organization=None)
        self.assertEqual(user_birthday_marker({"request": SimpleNamespace(membership=viewer)}, None), "")
