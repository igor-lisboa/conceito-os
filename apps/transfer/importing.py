"""Saves one exported page into this instance's organization (DTR-004 to DTR-008).

A page is saved whole or not at all, and the same page can be sent again: a row that is already here is kept, or
replaced when the caller asks for it. Rows are written the way Django loads a backup (`raw`), so the original dates
stay and no email or other side effect starts.
"""

from collections import Counter

from django.core.exceptions import ValidationError
from django.db import DatabaseError, transaction
from django.utils import timezone

from apps.accounts.models import Membership, User
from apps.accounts.roles import Role
from apps.clients.models import Client
from apps.core.audit import DjangoAuditLog
from apps.finance.models import FinanceCategory
from apps.finance.services import create_default_categories
from apps.production.board import ensure_standard_columns
from apps.production.domain.board import ColumnKind
from apps.production.models import BoardColumn

from .errors import TransferRefused
from .registry import BY_LABEL, COPIED, IMPORTED, MATCHED, USER_LEFT_OUT, columns_of, has_own_client, schema_version


def import_page(organization, page, *, replace=False):
    if not isinstance(page, dict) or page.get("schema") != schema_version():
        raise TransferRefused("The two instances do not have the same version. Deploy the same version on both.")
    try:
        with transaction.atomic():
            return _PageImport(organization, page, replace).run()
    except (KeyError, TypeError, ValueError, AttributeError, ValidationError) as error:
        raise TransferRefused("The page is not in the expected format.") from error
    except DatabaseError as error:
        raise TransferRefused("A record clashes with one that is already here. Nothing of this page was saved."
                              ) from error


class _PageImport:
    def __init__(self, organization, page, replace):
        self.organization = organization
        self.page = page
        self.replace = replace
        self.client_id = str(Client._meta.pk.to_python(page["client"]))
        # {id on the other instance: id here}, for the shared records that are not the same row.
        self.ids = {}
        self.without_access = []
        self.done = Counter(created=0, replaced=0, kept=0)

    def run(self):
        unknown = {row["table"] for row in self.page["rows"]} - set(BY_LABEL)
        if unknown or set(self.page["shared"]) != set(MATCHED):
            raise TransferRefused("The page has a table this instance does not copy.")
        shared = self.page["shared"]
        self._match_people(shared["accounts.User"], shared["accounts.Membership"])
        self._match_columns(shared["production.BoardColumn"])
        self._match_categories(shared["finance.FinanceCategory"])
        for copied in COPIED:
            rows = [row for row in self.page["rows"] if row["table"] == copied.label]
            if rows:
                self._save(copied, rows)
        return {**self.done, "without_access": self.without_access}

    # --- The client's own rows ---------------------------------------------------------------------------------

    def _save(self, copied, rows):
        items = [(self._build(copied.model, row, copied.left_out), row) for row in rows]
        self._check_client(copied, items)
        self._check_links(copied, [item for item, _row in items])
        here = self._already_here(copied.model, [item.pk for item, _row in items])
        for item, row in items:
            if item.pk in here and (not self.replace or copied.never_replaced):
                self.done["kept"] += 1
                continue
            if copied.on_arrival:
                copied.on_arrival(item)
            self._write(item, new=item.pk not in here)
            for name, chosen in row["many"].items():
                people = [self._translated(pk) for pk in chosen]
                if not set(people) <= self._people_here:
                    raise TransferRefused(f"{copied.label} names a person who is not in the page.")
                getattr(item, name).set(people)
            self.done["created" if item.pk not in here else "replaced"] += 1
        if copied.model is Client:
            DjangoAuditLog().record(
                organization_id=self.organization.pk, actor_user_id=None, action=IMPORTED, entity_type="Client",
                entity_id=self.client_id, metadata={"replaced": self.replace},
            )

    def _build(self, model, row, left_out=()):
        columns = columns_of(model, left_out)
        if set(row["fields"]) != {field.attname for field in columns}:
            raise TransferRefused(f"{model._meta.label} does not have the expected columns.")
        item = model()
        for field in columns:
            if field.name == "organization":  # never the one in the page
                item.organization_id = self.organization.pk
                continue
            value = self._translated(row["fields"][field.attname])
            reader = field.target_field if field.is_relation else field
            setattr(item, field.attname, reader.to_python(value))
        return item

    def _translated(self, value):
        """The value with every id of a shared record changed to the id it has here, inside JSON too."""
        if isinstance(value, str):
            return self.ids.get(value, value)
        if isinstance(value, list):
            return [self._translated(item) for item in value]
        if isinstance(value, dict):
            return {self._translated(key): self._translated(item) for key, item in value.items()}
        return value

    def _write(self, item, *, new):
        item.save_base(raw=True, force_insert=new, force_update=not new)

    def _check_client(self, copied, items):
        """A page brings one client only."""
        for item, _row in items:
            if copied.model is Client:
                owner = item.pk
                taken = Client.objects.filter(organization=self.organization, name=item.name).exclude(pk=item.pk)
                if taken.exists():
                    raise TransferRefused(
                        f"Another client here is already called {item.name}. Rename one of them and try again."
                    )
            else:
                owner = item.client_id if has_own_client(copied) else None
            if owner is not None and str(owner) != self.client_id:
                raise TransferRefused("The page has a record of another client.")

    def _already_here(self, model, ids):
        """The ids that exist here. One that belongs to another organization is never touched (SEC-002)."""
        found = dict(model._base_manager.filter(pk__in=ids).values_list("pk", "organization_id"))
        if any(owner != self.organization.pk for owner in found.values()):
            raise TransferRefused("A record of this page belongs to another organization here.")
        return set(found)

    def _check_links(self, copied, items):
        """Every link leads to a record of this organization, so a page cannot reach another one's data."""
        for field in columns_of(copied.model, copied.left_out):
            if not field.is_relation or field.name == "organization":
                continue
            wanted = {getattr(item, field.attname) for item in items} - {None}
            if field.related_model is User:
                missing = {str(pk) for pk in wanted} - self._people_here
            else:
                missing = wanted - self._already_here(field.related_model, wanted)
            if missing:
                raise TransferRefused(
                    f"{copied.label} points to a {field.related_model._meta.label} that is not here. Send the pages in "
                    "order; if the client changed during the copy, run it again."
                )
        for field in copied.model._meta.local_many_to_many:
            if field.related_model is not User:
                raise NotImplementedError(f"{copied.label}.{field.name}: check this link before copying it.")

    # --- Shared records ----------------------------------------------------------------------------------------

    def _match_people(self, users, memberships):
        """The same person is the one with the same id or the same email (DTR-005)."""
        for row in users:
            person = self._build(User, row, USER_LEFT_OUT)
            person.email = person.email.lower()
            known = (User.objects.filter(pk=person.pk).first()
                     or User.objects.filter(email__iexact=person.email).first())
            if known is None:
                person.username = person.email
                if User.objects.filter(username=person.username).exists():
                    person.username = str(person.pk)
                person.set_unusable_password()  # each person sets their own, here (SEC-023)
                self._write(person, new=True)
                known = person
            self.ids[str(person.pk)] = str(known.pk)
        self._people_here = set(self.ids.values())
        for row in memberships:
            member = self._build(Membership, row)
            known = Membership.all_objects.filter(user=member.user_id, organization=self.organization).first()
            if known is None:
                if str(member.user_id) not in self._people_here:
                    raise TransferRefused("The page has a member without the person.")
                # A person of the client keeps their access to the client. A team member arrives without access: only
                # an owner here decides who joins the team, with the "restore" of the team page (AUTH-024).
                if member.role != Role.CLIENT.value and member.deleted_at is None:
                    member.deleted_at = timezone.now()
                    self.without_access.append(User.objects.get(pk=member.user_id).email)
                self._already_here(Membership, [member.pk])
                self._write(member, new=True)
                known = member
            self.ids[row["fields"]["id"]] = str(known.pk)

    def _match_columns(self, rows):
        """The same standard column, or one with the same name and kind."""
        if rows:
            ensure_standard_columns(self.organization.pk)
        here = BoardColumn.objects.filter(organization=self.organization)
        for row in rows:
            column = self._build(BoardColumn, row)
            same = here.filter(standard_key=column.standard_key) if column.standard_key else here.filter(
                standard_key="", name=column.name, kind=column.kind)
            known = here.filter(pk=column.pk).first() or same.order_by("archived_at").first()
            if known is None:
                self._place_before_published(column)
                self._already_here(BoardColumn, [column.pk])
                self._write(column, new=True)
                known = column
            self.ids[str(column.pk)] = str(known.pk)

    def _place_before_published(self, column):
        """Published stays the last column (G-02)."""
        columns = BoardColumn.objects.filter(organization=self.organization)
        published = columns.filter(kind=ColumnKind.PUBLISHED.value, archived_at__isnull=True).first()
        if published is not None:
            column.position = published.position
            published.position += 1
            published.save(update_fields=["position"])

    def _match_categories(self, rows):
        if rows:
            create_default_categories(self.organization)
        here = FinanceCategory.objects.filter(organization=self.organization)
        for row in rows:
            category = self._build(FinanceCategory, row)
            known = (here.filter(pk=category.pk).first()
                     or here.filter(type=category.type, name__iexact=category.name).order_by("archived_at").first())
            if known is None:
                self._already_here(FinanceCategory, [category.pk])
                self._write(category, new=True)
                known = category
            self.ids[str(category.pk)] = str(known.pk)
