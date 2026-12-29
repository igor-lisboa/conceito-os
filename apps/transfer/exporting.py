"""One client's data as pages of JSON (DTR-001 to DTR-005).

A page stands alone: it holds the rows and the shared records (people, columns, categories) those rows point to. No
state is kept between pages; `next` says where to go on. The caller has already checked the access.
"""

import datetime as dt
import json
import uuid
from decimal import Decimal

from apps.accounts.models import Membership, User
from apps.core.audit import DjangoAuditLog
from apps.finance.models import FinanceCategory
from apps.production.models import BoardColumn

from .errors import TransferRefused
from .registry import BY_LABEL, COPIED, EXPORTED, USER_LEFT_OUT, columns_of, rows_of, schema_version

PAGE_ROWS = 200
# The hosting refuses a request over 4.5 MB and Django one over 2.5 MB: a page stays well under both.
PAGE_BYTES = 1_000_000


def summary(client):
    """How many rows of each table the client has here. Two instances with the same numbers have the same rows."""
    return {
        "client": str(client.pk), "name": client.name, "schema": schema_version(),
        "rows": {copied.label: rows_of(copied, client).count() for copied in COPIED},
    }


def export_page(client, cursor=""):
    position, after = _read_cursor(cursor)
    if not cursor:
        DjangoAuditLog().record(
            organization_id=client.organization_id, actor_user_id=None, action=EXPORTED, entity_type="Client",
            entity_id=client.pk, metadata={},
        )
    objects, rows, size, following = [], [], 0, None
    while position < len(COPIED) and following is None:
        copied = COPIED[position]
        found = rows_of(copied, client).order_by("pk")
        if after:
            found = found.filter(pk__gt=after)
        room = PAGE_ROWS - len(rows)
        batch = list(found[:room + 1])
        for item in batch:
            row = {"table": copied.label, **encode(item, copied.left_out)}
            row_size = len(json.dumps(row))
            if len(rows) == PAGE_ROWS or (rows and size + row_size > PAGE_BYTES):
                following = f"{copied.label}:{after}" if after else f"{copied.label}:"
                break
            objects.append(item)
            rows.append(row)
            size += row_size
            after = str(item.pk)
        else:
            position, after = position + 1, None
    left_behind = _drop_links_to_others(client, rows)
    return {
        "schema": schema_version(), "client": str(client.pk), "rows": rows,
        "shared": _shared_records(client.organization_id, rows),
        "left_behind": left_behind, "next": following,
    }


def _read_cursor(cursor):
    if not cursor:
        return 0, None
    label, _, after = cursor.partition(":")
    if label not in BY_LABEL:
        raise TransferRefused("Unknown cursor.")
    try:
        after = str(uuid.UUID(after)) if after else None
    except ValueError as error:
        raise TransferRefused("Unknown cursor.") from error
    return COPIED.index(BY_LABEL[label]), after


def encode(item, left_out=()):
    """Every column as JSON, with nothing rounded: times keep their microseconds, money is text."""
    fields = {field.attname: _plain(getattr(item, field.attname)) for field in columns_of(type(item), left_out)}
    many = {
        field.name: sorted(str(pk) for pk in getattr(item, field.name).values_list("pk", flat=True))
        for field in item._meta.local_many_to_many
        if field.name not in ("groups", "user_permissions")
    }
    return {"fields": fields, "many": many}


def _plain(value):
    if isinstance(value, dt.date | dt.time):  # a datetime is a date too
        return value.isoformat()
    if isinstance(value, uuid.UUID | Decimal):
        return str(value)
    return value


def _drop_links_to_others(client, rows):
    """Empty the optional links to a record that is not this client's, and say so (DTR-004).

    For example a task of this client about a lead that became another client.
    """
    left_behind = []
    for copied in COPIED:
        mine = [row for row in rows if row["table"] == copied.label]
        for field in columns_of(copied.model, copied.left_out) if mine else ():
            target = BY_LABEL.get(field.related_model._meta.label) if field.related_model else None
            wanted = {row["fields"][field.attname] for row in mine} - {None} if target else set()
            if not wanted:
                continue
            here = {str(pk) for pk in rows_of(target, client).filter(pk__in=wanted).values_list("pk", flat=True)}
            for row in mine:
                value = row["fields"][field.attname]
                if value is None or value in here:
                    continue
                if not field.null:
                    raise TransferRefused(f"{copied.label} {row['fields']['id']} points to another client's record.")
                row["fields"][field.attname] = None
                left_behind.append({
                    "table": copied.label, "id": row["fields"]["id"], "field": field.name, "value": value,
                })
    return left_behind


def _shared_records(organization_id, rows):
    """The people, columns and categories the rows name, by a link or by an id inside a JSON column."""
    named = set()
    for row in rows:
        named.update(_ids_in(row))
    memberships = Membership.all_objects.filter(organization_id=organization_id)
    members = list(memberships.filter(pk__in=named))
    people = _linked_people(rows) | {member.user_id for member in members}
    people |= set(memberships.filter(user_id__in=named).values_list("user_id", flat=True))
    members = memberships.filter(user_id__in=people)
    return {
        "accounts.User": [encode(user, USER_LEFT_OUT) for user in User.objects.filter(pk__in=people)],
        "accounts.Membership": [encode(member) for member in members],
        "production.BoardColumn": [
            encode(column) for column in BoardColumn.objects.filter(organization_id=organization_id, pk__in=named)
        ],
        "finance.FinanceCategory": [
            encode(item) for item in FinanceCategory.objects.filter(organization_id=organization_id, pk__in=named)
        ],
    }


def _linked_people(rows):
    """People a row links to directly: they travel even when they were never members (a platform administrator)."""
    found = set()
    for row in rows:
        for field in (*BY_LABEL[row["table"]].model._meta.concrete_fields,
                      *BY_LABEL[row["table"]].model._meta.local_many_to_many):
            if field.related_model is not User:
                continue
            values = row["many"][field.name] if field.many_to_many else [row["fields"][field.attname]]
            found.update(uuid.UUID(value) for value in values if value)
    return found


def _ids_in(value):
    """Every id written anywhere inside a row."""
    if isinstance(value, dict):
        for key, item in value.items():
            yield from _ids_in(key)
            yield from _ids_in(item)
    elif isinstance(value, list):
        for item in value:
            yield from _ids_in(item)
    elif isinstance(value, str) and len(value) == 36:
        try:
            yield uuid.UUID(value)
        except ValueError:
            return
