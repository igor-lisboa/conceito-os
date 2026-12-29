"""Finance categories: the owner adds, renames and archives them (DLV-070; FIN-007, FIN-019).

Rules live here. Only the owner may manage categories (FIN-007, PRM-015); a category is never deleted;
an archived category is not offered for new entries but stays on old ones (FIN-019).
"""

from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext

from apps.accounts.permissions import Capability, require_capability
from apps.core.audit import record_event
from apps.core.exceptions import DomainError, NotFound

from .models import CategoryType, FinanceCategory

CATEGORY_CREATED = "finance.category_created"
CATEGORY_RENAMED = "finance.category_renamed"
CATEGORY_ARCHIVED = "finance.category_archived"

NAME_MAX_LENGTH = 80

# The default list (FIN-019, G-18 Claude's call, PROPOSAL). Stored as typed data, not as UI text.
DEFAULT_CATEGORIES = {
    CategoryType.INCOME: ["Receita recorrente", "Caixa", "Outras receitas"],
    CategoryType.EXPENSE: [
        "Despesas operacionais",
        "Despesas variáveis",
        "Despesas administrativas",
        "Impostos",
        "Investimentos",
        "Despesas outros",
    ],
}


def _clean_name(name):
    name = (name or "").strip()
    if not name:
        raise DomainError("Enter a name for the category.")
    if len(name) > NAME_MAX_LENGTH:
        raise DomainError("The name is too long.")
    return name


def _check_type(category_type):
    if category_type not in CategoryType.values():
        raise DomainError("Unknown category type.")


def _name_taken(organization, category_type, name, exclude_pk=None):
    query = FinanceCategory.objects.filter(
        organization=organization, type=category_type, name__iexact=name
    )
    if exclude_pk is not None:
        query = query.exclude(pk=exclude_pk)
    return query.exists()


def scoped_category(membership, category_pk):
    category = FinanceCategory.objects.filter(organization=membership.organization, pk=category_pk).first()
    if category is None:
        raise NotFound("Category not found.")
    return category


@transaction.atomic
def ensure_default_categories(membership):
    """Create the default list the first time the organization opens its categories."""
    require_capability(membership, Capability.MANAGE_FINANCE)
    create_default_categories(membership.organization)


def create_default_categories(organization):
    """The default list, for an organization that has no category yet. The caller has checked the access."""
    if FinanceCategory.objects.filter(organization=organization).exists():
        return
    for category_type, names in DEFAULT_CATEGORIES.items():
        FinanceCategory.objects.bulk_create(
            FinanceCategory(organization=organization, type=category_type.value, name=name) for name in names
        )


@transaction.atomic
def create_category(membership, category_type, name):
    require_capability(membership, Capability.MANAGE_FINANCE)
    _check_type(category_type)
    name = _clean_name(name)
    if _name_taken(membership.organization, category_type, name):
        raise DomainError("A category with this name already exists.")
    category = FinanceCategory.objects.create(
        organization=membership.organization, type=category_type, name=name
    )
    record_event(
        organization=membership.organization,
        actor=membership.user,
        action=CATEGORY_CREATED,
        entity=category,
        metadata={"type": category_type, "name": name},
    )
    return category


@transaction.atomic
def rename_category(membership, category_pk, name):
    require_capability(membership, Capability.MANAGE_FINANCE)
    category = scoped_category(membership, category_pk)
    name = _clean_name(name)
    if name == category.name:
        return category
    if _name_taken(membership.organization, category.type, name, exclude_pk=category.pk):
        raise DomainError("A category with this name already exists.")
    previous = category.name
    category.name = name
    category.save(update_fields=["name"])
    record_event(
        organization=membership.organization,
        actor=membership.user,
        action=CATEGORY_RENAMED,
        entity=category,
        metadata={"from": previous, "to": name},
    )
    return category


@transaction.atomic
def archive_category(membership, category_pk):
    require_capability(membership, Capability.MANAGE_FINANCE)
    category = scoped_category(membership, category_pk)
    if category.is_archived:
        return category
    category.archived_at = timezone.now()
    category.save(update_fields=["archived_at"])
    record_event(
        organization=membership.organization,
        actor=membership.user,
        action=CATEGORY_ARCHIVED,
        entity=category,
        metadata={"type": category.type, "name": category.name},
    )
    return category


def category_for_entry(membership, category_pk, entry_type):
    """The category an entry may use: it must exist, be of the entry's type and not be archived (FIN-011, FIN-019).

    The entries (DLV-071) call this, so an income category can never be used on an expense.
    """
    require_capability(membership, Capability.MANAGE_FINANCE)
    category = scoped_category(membership, category_pk)
    if category.type != entry_type:
        raise DomainError("The category does not match the type of the entry.")
    if category.is_archived:
        raise DomainError("This category is archived and cannot be used for new entries.")
    return category


def categories_by_type(membership):
    """Active and archived categories, grouped by type, for the owner's page."""
    require_capability(membership, Capability.MANAGE_FINANCE)
    ensure_default_categories(membership)
    categories = FinanceCategory.objects.filter(organization=membership.organization)
    return [
        (category_type.value, gettext(category_type.label), [c for c in categories if c.type == category_type.value])
        for category_type in CategoryType
    ]
