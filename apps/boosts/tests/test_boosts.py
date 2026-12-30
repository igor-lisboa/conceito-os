"""Paid boosts ledger (DLV-076; BST-001 to BST-012; D-79, G-25). Figures are hand-calculated.

Tests cite the rules they check. Amounts are in reais.
"""

from datetime import date
from decimal import Decimal
from types import SimpleNamespace

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.accounts.roles import Role
from apps.boosts import metrics, services
from apps.boosts.models import Boost
from apps.clients.models import Client, ClientAccess
from apps.core.exceptions import DomainError, Forbidden, NotFound
from apps.core.models import AuditEvent
from apps.core.testing import make_membership, make_organization, make_owner

JUNE = date(2027, 6, 10)


def brl(**values):
    """A totals row in Brazilian reais (D-130)."""
    return SimpleNamespace(budget_currency="BRL", spent_currency="BRL", **values)


class MetricTests(TestCase):
    def test_new_results_is_after_minus_before_and_nd_when_either_is_empty(self):  # BST-004
        self.assertEqual(metrics.new_results(100, 150), 50)
        self.assertEqual(metrics.new_results(200, 150), -50)
        self.assertIsNone(metrics.new_results(None, 150))
        self.assertIsNone(metrics.new_results(100, None))

    def test_cost_per_result_is_spent_over_new_results_and_nd_when_not_above_zero(self):  # BST-005
        self.assertEqual(metrics.cost_per_result(Decimal("300.00"), 50), Decimal("6.00"))
        self.assertEqual(metrics.cost_per_result(Decimal("0.00"), 50), Decimal("0.00"))  # zero spent is a value
        self.assertIsNone(metrics.cost_per_result(Decimal("300.00"), 0))
        self.assertIsNone(metrics.cost_per_result(Decimal("300.00"), -5))
        self.assertIsNone(metrics.cost_per_result(None, 50))

    def test_totals_leave_out_and_count_the_rows_that_lack_a_value(self):  # BST-007
        rows = [
            brl(budget=Decimal("100"), spent=Decimal("100"), new_results=10),
            brl(budget=None, spent=Decimal("200"), new_results=None),
            brl(budget=Decimal("50"), spent=None, new_results=5),
        ]

        figures = metrics.totals(rows)

        self.assertEqual(figures["budget"], {"BRL": Decimal("150")})
        self.assertEqual(figures["budget_missing"], 1)
        self.assertEqual(figures["spent"], {"BRL": Decimal("300")})
        self.assertEqual(figures["spent_missing"], 1)
        self.assertEqual(figures["new_results"], 15)
        self.assertEqual(figures["new_results_missing"], 1)
        # only the first row has both spent and new results: 100 / 10
        self.assertEqual(figures["cost_per_result"], {"BRL": Decimal("10.00")})

    def test_nothing_known_is_not_zero(self):  # BST-007: missing data is N/D
        self.assertIsNone(metrics.totals([brl(budget=None, spent=None, new_results=None)])["new_results"])


class LedgerBase(TestCase):
    def setUp(self):
        self.agency = make_organization("Agência Sol")
        self.owner = make_owner(self.agency)
        self.manager = make_membership(self.agency, Role.ACCOUNT_MANAGER, username="gerente")
        self.creative = make_membership(self.agency, Role.CREATIVE, username="criativa")
        self.freelancer = make_membership(self.agency, Role.FREELANCER, username="freela")
        self.padaria = Client.objects.create(organization=self.agency, name="Padaria")
        self.clinica = Client.objects.create(organization=self.agency, name="Clínica")
        ClientAccess.objects.create(organization=self.agency, client=self.padaria, membership=self.manager)

    def boost(self, membership=None, client=None, when=JUNE, **overrides):
        values = {
            "date": when,
            "client_pk": str((client or self.padaria).pk),
            "theme": "Promoção",
            "metric": "followers",
        }
        values.update(overrides)
        return services.create_boost(membership or self.owner, **values)


class CreateAndValidateTests(LedgerBase):
    def test_a_new_boost_starts_in_analysis_and_the_audit_has_no_text(self):  # BST-002, BST-010
        boost = self.boost(theme="Segredo do cliente")

        self.assertEqual(boost.status, "analysis")
        event = AuditEvent.objects.get(action=services.BOOST_CREATED)
        self.assertNotIn("Segredo", str(event.metadata))

    def test_the_date_client_and_metric_are_required(self):  # BST-002
        with self.assertRaisesMessage(DomainError, "Enter the date."):
            services.create_boost(self.owner, client_pk=str(self.padaria.pk), metric="followers")
        with self.assertRaisesMessage(DomainError, "Choose a client you can see."):
            self.boost(client_pk="")
        with self.assertRaisesMessage(DomainError, "Choose the metric."):
            self.boost(metric="")

    def test_the_lists_are_fixed(self):  # BST-008
        with self.assertRaisesMessage(DomainError, "Choose the metric."):
            self.boost(metric="curtidas")
        with self.assertRaisesMessage(DomainError, "Choose a phase from the list."):
            self.boost(phase="inventada")
        with self.assertRaisesMessage(DomainError, "Choose a result from the list."):
            self.boost(result="inventado")

    def test_before_after_and_duration_are_whole_numbers_zero_or_more(self):  # BST-003
        with self.assertRaisesMessage(DomainError, "Enter a whole number, zero or more."):
            self.boost(before=-1)
        with self.assertRaisesMessage(DomainError, "Enter an amount of 0 or more."):
            self.boost(spent=Decimal("-3"))

    def test_a_manager_cannot_create_for_a_client_they_cannot_see(self):  # BST-009
        with self.assertRaisesMessage(DomainError, "Choose a client you can see."):
            self.boost(membership=self.manager, client=self.clinica)

    def test_creatives_and_freelancers_cannot_use_the_ledger(self):  # BST-009
        with self.assertRaises(Forbidden):
            services.list_boosts(self.creative, 2027, 6)
        with self.assertRaises(Forbidden):
            self.boost(membership=self.freelancer)


class VisibilityTests(LedgerBase):
    def test_a_manager_sees_only_the_boosts_of_their_clients(self):  # BST-009
        mine = self.boost(client=self.padaria)
        theirs = self.boost(client=self.clinica)

        visible = services.list_boosts(self.manager, 2027, 6)

        self.assertIn(mine, visible)
        self.assertNotIn(theirs, visible)
        with self.assertRaises(NotFound):
            services.scoped_boost(self.manager, theirs.pk)

    def test_boosts_of_an_archived_client_stay_visible_to_the_owner(self):  # BST spec exceptions
        boost = self.boost(client=self.clinica)
        self.clinica.archived_at = timezone.now()
        self.clinica.save(update_fields=["archived_at"])

        self.assertIn(boost, services.list_boosts(self.owner, 2027, 6))

    def test_the_month_and_client_filters(self):  # BST-006
        june = self.boost(client=self.padaria, when=date(2027, 6, 1))
        july = self.boost(client=self.padaria, when=date(2027, 7, 1))
        other = self.boost(client=self.clinica, when=date(2027, 6, 20))

        self.assertEqual(services.list_boosts(self.owner, 2027, 6), [june, other])
        self.assertEqual(services.list_boosts(self.owner, 2027, 6, str(self.clinica.pk)), [other])
        self.assertEqual(services.list_boosts(self.owner, 2027, 7), [july])


class ComputedFieldsTests(LedgerBase):
    def test_new_results_and_cost_per_result_come_from_the_typed_values(self):  # BST-004, BST-005
        boost = self.boost(before=1000, after=1200, spent=Decimal("300.00"))

        self.assertEqual(boost.new_results, 200)
        self.assertEqual(boost.cost_per_result, Decimal("1.50"))

    def test_nd_when_after_is_missing(self):  # BST-004
        boost = self.boost(before=1000, spent=Decimal("300.00"))

        self.assertIsNone(boost.new_results)
        self.assertIsNone(boost.cost_per_result)


class EditAndDeleteTests(LedgerBase):
    def test_an_edit_is_audited_with_the_changed_field_names_only(self):  # BST-010
        boost = self.boost(theme="Antigo")

        services.update_boost(
            self.owner, boost.pk, date=JUNE, client_pk=str(self.padaria.pk), metric="followers",
            theme="Novo texto secreto", status="active",
        )

        event = AuditEvent.objects.get(action=services.BOOST_UPDATED)
        self.assertEqual(event.metadata["fields"], ["status", "theme"])
        self.assertNotIn("secreto", str(event.metadata))

    def test_a_delete_is_soft_and_audited(self):  # DAT-007, BST-010
        boost = self.boost()

        services.delete_boost(self.owner, boost.pk)

        self.assertFalse(Boost.objects.filter(pk=boost.pk).exists())
        self.assertIsNotNone(Boost.all_objects.get(pk=boost.pk).deleted_at)
        self.assertTrue(AuditEvent.objects.filter(action=services.BOOST_DELETED).exists())


class ViewTests(LedgerBase):
    def test_the_owner_sees_the_ledger_with_totals_and_nd(self):  # BST-012
        self.boost(before=1000, after=1200, spent=Decimal("300.00"))
        self.client.force_login(self.owner.user)

        response = self.client.get(reverse("boosts_list"), {"month": "2027-06"})

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Totals")
        self.assertContains(response, "R$ 300,00")
        self.assertContains(response, "N/D")

    def test_an_empty_month_shows_the_empty_state(self):  # BST-012
        self.client.force_login(self.owner.user)

        response = self.client.get(reverse("boosts_list"), {"month": "2030-01"})

        self.assertContains(response, "No boosts this month")

    def test_the_owner_creates_a_boost_from_the_form(self):  # BST-002
        self.client.force_login(self.owner.user)

        response = self.client.post(
            reverse("boosts_create"),
            {"date": "2027-06-10", "client_pk": str(self.padaria.pk), "metric": "clicks",
             "status": "analysis", "budget": "1.500,00"},
        )

        self.assertRedirects(response, reverse("boosts_list") + "?month=2027-06")
        self.assertEqual(Boost.objects.get().budget, Decimal("1500.00"))

    def test_a_manager_cannot_post_a_boost_for_another_client(self):  # BST-009
        self.client.force_login(self.manager.user)

        response = self.client.post(
            reverse("boosts_create"),
            {"date": "2027-06-10", "client_pk": str(self.clinica.pk), "metric": "clicks", "status": "analysis"},
        )

        # The form only offers the person's own clients, so the post comes back with the form and no boost
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Boost.objects.exists())

    def test_editing_another_clients_boost_is_not_found(self):  # BST-009
        other = self.boost(client=self.clinica)
        self.client.force_login(self.manager.user)

        response = self.client.get(reverse("boosts_edit", args=[other.pk]))

        self.assertEqual(response.status_code, 404)

    def test_creatives_get_forbidden_on_the_pages(self):  # BST-009
        self.client.force_login(self.creative.user)

        self.assertEqual(self.client.get(reverse("boosts_list")).status_code, 403)
        self.assertEqual(self.client.get(reverse("boosts_create")).status_code, 403)

    def test_a_client_person_gets_forbidden(self):  # BST-009, PRM
        person = make_membership(self.agency, Role.CLIENT, username="cliente")
        self.client.force_login(person.user)

        self.assertEqual(self.client.get(reverse("boosts_list")).status_code, 403)

    def test_a_delete_from_the_list(self):  # BST-010
        boost = self.boost()
        self.client.force_login(self.owner.user)

        response = self.client.post(reverse("boosts_delete", args=[boost.pk]))

        self.assertRedirects(response, reverse("boosts_list"))
        self.assertFalse(Boost.objects.filter(pk=boost.pk).exists())


class FormErrorAnnouncementTests(LedgerBase):
    def test_a_form_error_is_announced_to_screen_readers(self):  # DLV-082: role="alert" on field errors
        self.client.force_login(self.owner.user)

        response = self.client.post(reverse("boosts_create"), {"client_pk": str(self.padaria.pk), "metric": "clicks"})

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'role="alert"')
