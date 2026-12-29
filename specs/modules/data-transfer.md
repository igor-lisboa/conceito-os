---
id: dtr
status: partially-implemented
phase: MVP
version: 1.0
updated: 2026-12-29
---

# Client data transfer between instances

## Goal

Copy clients, with everything they have, from one instance of this project to another, leaving nothing behind (Igor, 2026-12-29, D-194). It is a tool for the people who run the instances, not a screen.

It is not the personal data export of one person ([SEC-009](../technical/security-privacy.md)) and not a backup ([NFR-040](../technical/non-functional.md)).

## Actors and permissions

Whoever holds the transfer token of an instance. No role of the platform gives access to it, not even owner, and there is no page. The token has the reach of an owner over **one** organization ([matrix](../product/01-roles-permissions.md)).

## When client data changes: the rule for every future feature

**A feature that adds client data is not done until the copy carries it.** Everything is decided in one file, `apps/transfer/registry.py`:

| What was added | What to do |
| --- | --- |
| A column on a table that is already copied | Nothing: every column travels. If it holds a secret (password, token, key), add it to `left_out` |
| A table with client data | Add it to `COPIED`, after the tables it points to, and add one record to `apps/transfer/tests/sample.py` |
| A table that clients share (like categories) | Add it to `MATCHED` and say in `importing.py` when two records are the same |
| A table that is not client data | Add it to `NOT_COPIED` with the reason |
| An id kept inside a JSON column | Nothing for a client's own records, people, board columns and categories. For another kind of shared record, see `_shared_records` in `exporting.py` |

A test fails while a table is in none of the lists, comes before a table it points to, has no record in the sample, or would send a secret.

## Requirements

- **DTR-001** An export MUST be read in pages, each complete in itself, with a cursor to the next. Page limits (200 records, about 1 MB) are a PROPOSAL: they stay under the hosting's request limit.
- **DTR-002** A copy MUST carry every record of the client in every table, deleted (hidden) records and the audit history included, with the original ids, dates, authors and amounts.
- **DTR-003** Every table of the project MUST be listed as copied, matched or not copied, with a reason for the last. A test MUST fail when a table is not listed.
- **DTR-004** A page MUST hold one client only. An optional link to another client's record is emptied and reported, never followed ([SEC-017](../technical/security-privacy.md)).
- **DTR-005** Shared records are matched, not doubled: a person by id or email, a board column by standard key or by name and kind, a finance category by type and name. One that does not exist is created. A person's profile, role and access that already exist on the target MUST NOT change.
- **DTR-006** Passwords, authenticator secrets, platform powers (staff, administrator) and approval link tokens MUST NOT leave the instance. So:
  - a person created by the copy has no password and sets one with "forgot password" ([SEC-023](../technical/security-privacy.md));
  - a team member arrives **without access**, and an owner restores them on the team page; a client's contact keeps the access to that client;
  - an approval link arrives revoked, and the team creates a new one.
- **DTR-007** Both instances MUST have the same data structure. A page from another structure is refused, so no column is lost in silence.
- **DTR-008** A page is saved whole or not at all, and can be sent again without doubling anything. A record already on the target is kept, unless replacement is asked for. Audit events, approval links and link accesses are never replaced. After a copy, the number of records of each table is compared on both sides, and a missing record is an error.
- **DTR-009** The API MUST be off unless `DATA_TRANSFER_ENABLED` is true. While it is off, or its setup is incomplete, every address answers 404, to everybody.
- **DTR-010** Each request MUST carry the instance's own token (`DATA_TRANSFER_TOKEN`, at least 32 characters) in the `Authorization` header. The token opens only the organization of `DATA_TRANSFER_ORGANIZATION`; another organization's client is not found, and a page can never write on or link to another organization's records.
- **DTR-011** The token and the data MUST travel over HTTPS only (plain HTTP is accepted for the same machine), are never put in an address, and are not cached. The client of the API does not follow redirects.
- **DTR-012** One command copies from one instance to the other: listed, chosen or all clients.
- **DTR-013** Each export and each import MUST be recorded in the audit log ([SEC-007](../technical/security-privacy.md)), without the data.

## Main flow

1. The same version of the project is deployed on both instances.
2. On each one the three variables are set, each with its own token ([deployment guide](../../docs/deployment.md)).
3. `python manage.py copy_clients --from <A> --to <B> --list`, then `--client <id>` or `--all`.
4. The command shows what was created, what was left out and who arrived without access.
5. `DATA_TRANSFER_ENABLED` is turned off on both.

## API

JSON, in English. Errors are `{"error": "..."}`: 401 wrong token, 404 off or not found, 409 refused, 413 too big.

| Request | Answer |
| --- | --- |
| `GET /api/transfer/clients/` | The clients of the organization, archived ones included |
| `GET /api/transfer/clients/<id>/` | How many records of each table the client has |
| `GET /api/transfer/clients/<id>/export/?cursor=` | One page: `schema`, `client`, `rows`, `shared`, `left_behind`, `next` (`null` on the last) |
| `POST /api/transfer/import/?existing=keep\|replace` | The body is one page. Answers `created`, `replaced`, `kept`, `without_access` |

## States and events

`client.data_exported` and `client.data_imported` ([events](../technical/states-events.md)). A copy sends no email and no notification. Reminders for due tasks run on both instances afterwards.

## Data

No table of its own. What travels and what does not: `apps/transfer/registry.py`. Not copied: notifications and each person's settings, sign-in data, the agency's opening balances, public holidays.

Files are links in this project, so the link travels and the file stays where it is.

## Exceptions and errors

- A client with the same name but another id on the target is refused: rename one of them.
- A change made on the source during a copy may be missed. The final comparison reports missing records; run the command again.
- "Keep" does not bring later changes of a record that is already there. "Replace" does, and changes made on the target are lost. Neither removes a record deleted for good on the source.

## Acceptance criteria

- [x] A client exported, imported into an empty instance and exported again is the same, record by record (DTR-002)
- [x] Off, wrong token, another organization and another client are all refused (DTR-004, DTR-009, DTR-010)
- [x] No password, token or secret is in a page (DTR-006)
- [x] A table missing from the registry fails a test (DTR-003)
- [ ] A copy between two PostgreSQL instances on the real hosting

## Out of scope

- Moving a client (the source keeps its data), continuous sync, and a page for it.
- Copying the agency's own data that belongs to no client.

## Open decisions

- D-194: Claude's calls, for Igor to confirm.

## Evidence

- 2026-12-29: `apps/transfer/`; tests `apps/transfer/tests/test_registry.py` (DTR-003, DTR-006), `test_round_trip.py` (DTR-001 to DTR-008), `test_api.py` (DTR-009 to DTR-013). Tried between two servers on one machine with the demo database (SQLite): 2 clients, 166 records, none missing; a second run created none. Not tried on PostgreSQL nor on the hosting.
