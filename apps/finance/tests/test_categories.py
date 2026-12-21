"""Finance categories (DLV-070; FIN-007, FIN-011, FIN-019; D-70, G-18; PRM-015)."""

from django.test import TestCase
from django.urls import reverse

from apps.accounts.roles import Role
from apps.core.exceptions import DomainError, Forbidden, NotFound
from apps.core.models import AuditEvent
from apps.core.testing import make_membership, make_organization, make_owner
from apps.finance import services
from apps.finance.models import FinanceCategory


class CategoryBase(TestCase):
    def setUp(self):
        self.agency = make_organization("Agência Sol")
        self.owner = make_owner(self.agency)
        self.manager = make_membership(self.agency, Role.ACCOUNT_MANAGER, username="gerente")
        self.manager.crm_access = True  # CRM access must not open finance (FIN-007)
        self.manager.save()
        self.creative = make_membership(self.agency, Role.CREATIVE, username="criativa")
        self.freelancer = make_membership(self.agency, Role.FREELANCER, username="freela")
        services.ensure_default_categories(self.owner)


class DefaultListTests(CategoryBase):
    def test_the_first_visit_creates_the_default_list_split_by_type(self):
        groups = services.categories_by_type(self.owner)

        by_type = {value: sorted(c.name for c in cats) for value, _label, cats in groups}
        self.assertEqual(by_type["income"], ["Caixa", "Outras receitas", "Receita recorrente"])
        self.assertEqual(
            by_type["expense"],
            sorted([
                "Despesas operacionais", "Despesas variáveis", "Despesas administrativas",
                "Impostos", "Investimentos", "Despesas outros",
            ]),
        )

    def test_the_default_list_is_created_only_once(self):
        services.categories_by_type(self.owner)
        archived = FinanceCategory.objects.get(name="Caixa")
        services.archive_category(self.owner, archived.pk)

        services.categories_by_type(self.owner)

        self.assertEqual(FinanceCategory.objects.filter(name="Caixa").count(), 1)


class CreateRenameArchiveTests(CategoryBase):
    def test_the_owner_adds_a_category_and_the_add_is_audited(self):
        category = services.create_category(self.owner, "expense", "Ferramentas")

        self.assertEqual(category.type, "expense")
        self.assertTrue(AuditEvent.objects.filter(action="finance.category_created").exists())

    def test_a_name_is_needed_and_the_type_must_be_known(self):
        with self.assertRaisesMessage(DomainError, "Enter a name for the category."):
            services.create_category(self.owner, "expense", "   ")
        with self.assertRaisesMessage(DomainError, "Unknown category type."):
            services.create_category(self.owner, "transfer", "Algo")

    def test_a_name_is_unique_within_its_type_ignoring_case(self):
        with self.assertRaisesMessage(DomainError, "A category with this name already exists."):
            services.create_category(self.owner, "expense", "impostos")
        # the same name under the other type is allowed
        services.create_category(self.owner, "income", "Impostos")

    def test_a_long_name_is_refused(self):
        with self.assertRaisesMessage(DomainError, "The name is too long."):
            services.create_category(self.owner, "income", "x" * 81)

    def test_the_owner_renames_and_the_rename_is_audited(self):
        category = FinanceCategory.objects.get(name="Impostos")

        services.rename_category(self.owner, category.pk, "Tributos")

        category.refresh_from_db()
        self.assertEqual(category.name, "Tributos")
        event = AuditEvent.objects.get(action="finance.category_renamed")
        self.assertEqual(event.metadata, {"from": "Impostos", "to": "Tributos"})

    def test_a_rename_onto_another_name_of_the_type_is_refused(self):
        category = FinanceCategory.objects.get(name="Impostos")

        with self.assertRaisesMessage(DomainError, "A category with this name already exists."):
            services.rename_category(self.owner, category.pk, "Investimentos")

    def test_archiving_keeps_the_row_and_is_audited_once(self):
        category = FinanceCategory.objects.get(name="Impostos")

        services.archive_category(self.owner, category.pk)
        services.archive_category(self.owner, category.pk)

        category.refresh_from_db()
        self.assertTrue(category.is_archived)
        self.assertEqual(AuditEvent.objects.filter(action="finance.category_archived").count(), 1)

    def test_there_is_no_delete_rule_a_category_is_archived_never_deleted(self):
        self.assertFalse(hasattr(services, "delete_category"))
        self.assertFalse(any("categories" in str(p.pattern) and "delete" in str(p.pattern)
                            for p in self._url_patterns()))

    def _url_patterns(self):
        from apps.finance.urls import urlpatterns

        return urlpatterns


class EntryCategoryTests(CategoryBase):
    def test_an_income_category_cannot_be_used_on_an_expense(self):
        income = FinanceCategory.objects.get(name="Caixa")

        with self.assertRaisesMessage(DomainError, "The category does not match the type of the entry."):
            services.category_for_entry(self.owner, income.pk, "expense")

    def test_an_archived_category_is_not_offered_for_new_entries(self):
        category = FinanceCategory.objects.get(name="Caixa")
        services.archive_category(self.owner, category.pk)

        with self.assertRaisesMessage(DomainError, "This category is archived and cannot be used for new entries."):
            services.category_for_entry(self.owner, category.pk, "income")

    def test_a_category_of_the_right_type_is_accepted(self):
        category = FinanceCategory.objects.get(name="Caixa")

        self.assertEqual(services.category_for_entry(self.owner, category.pk, "income"), category)

    def test_another_organizations_category_is_not_found(self):
        outsider = make_owner(make_organization("Outra Agência"))
        category = FinanceCategory.objects.get(name="Caixa")

        with self.assertRaises(NotFound):
            services.category_for_entry(outsider, category.pk, "income")


class PermissionTests(CategoryBase):
    def test_the_account_manager_with_crm_access_is_refused(self):
        with self.assertRaises(Forbidden):
            services.categories_by_type(self.manager)
        with self.assertRaises(Forbidden):
            services.create_category(self.manager, "income", "Nova")

    def test_a_creative_and_a_freelancer_are_refused(self):
        for membership in (self.creative, self.freelancer):
            with self.assertRaises(Forbidden):
                services.categories_by_type(membership)

    def test_every_finance_route_answers_403_to_a_manager(self):
        self.client.force_login(self.manager.user)
        category = FinanceCategory.objects.get(name="Caixa")

        self.assertEqual(self.client.get(reverse("finance_categories")).status_code, 403)
        self.assertEqual(
            self.client.post(reverse("finance_category_create"), {"type": "income", "name": "Nova"}).status_code,
            403,
        )
        self.assertEqual(
            self.client.post(reverse("finance_category_archive", args=[category.pk])).status_code, 403
        )
        category.refresh_from_db()
        self.assertFalse(category.is_archived)

    def test_the_owner_gets_the_page_with_the_categories(self):
        self.client.force_login(self.owner.user)

        response = self.client.get(reverse("finance_categories"))

        self.assertContains(response, "Receita recorrente")
        self.assertContains(response, "Despesas outros")

    def test_the_owner_posts_through_the_page(self):
        self.client.force_login(self.owner.user)

        response = self.client.post(
            reverse("finance_category_create"), {"type": "expense", "name": "Software"}, follow=True
        )

        self.assertContains(response, "Category added.")
        self.assertTrue(FinanceCategory.objects.filter(name="Software").exists())

    def test_a_refused_rename_shows_the_message_and_keeps_the_name(self):
        self.client.force_login(self.owner.user)
        category = FinanceCategory.objects.get(name="Impostos")

        response = self.client.post(
            reverse("finance_category_rename", args=[category.pk]), {"name": "Investimentos"}, follow=True
        )

        self.assertContains(response, "A category with this name already exists.")
        category.refresh_from_db()
        self.assertEqual(category.name, "Impostos")
