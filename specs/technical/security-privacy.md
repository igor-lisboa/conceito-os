---
id: sec
status: draft
phase: all
version: 1.16
updated: 2026-12-30
---

# Security, multi-tenancy and privacy (LGPD)

LGPD = Lei Geral de Proteção de Dados, Brazil's data protection law.

## Requirements

- **SEC-001** Strong authentication; MFA according to risk; session protection (idle sign-out after 8 hours without activity, a PROPOSAL pending confirmation; decided 2026-11-16, answer 6A); failed login never reveals whether an account exists ([AUTH](../modules/auth-organization.md)).
- **SEC-002** Tenant isolation by `organization_id`; authorization by organization, user and client.
- **SEC-003** Row Level Security where applicable, **with tests** proving isolation. *Not built: isolation is in the application code, tested (TD-S7).*
- **SEC-004** Private storage; signed short-lived links; permissions checked when the link is issued. *Not built: there is no file storage (D-106).*
- **SEC-005** Network tokens encrypted; no secrets in the browser; revocation.
- **SEC-006** Least privilege; invitations expire; access revocable.
- **SEC-007** Audit of approvals, publishing, export/deletion, permission changes and administrative access.
- **SEC-008** Abuse prevention (rate limits, quotas) and IDOR protection.
- **SEC-009** LGPD: legal bases and consents, data export, incident handling. Retention (decided 2026-11-16, D-17): everything is kept forever; personal data is anonymized on request or at contract end ([DAT-011](data-model.md)). Legal bases per data type remain open until the legal review. *Export built 2026-12-29 (D-101, DLV-095): each person downloads their own data in JSON from their account page; an owner does it for a team or client person, removed people included; CRM people do it for a lead. The file has one company's data only and never what other people wrote. Every export is audited (`person.data_exported`, `lead.data_exported`) without the data, and no cache may keep it. A visitor of an approval link has no account, so their typed name, IP address and messages are not in any export: open, to be answered by hand.*
- **SEC-025** The client transfer API is the one way to read or write client data without a signed-in person or an approval link. It is off by default and MUST follow [DTR-004 to DTR-013](../modules/data-transfer.md) (D-194).
- **SEC-010** The SaaS administrator cannot read tenants' private data indiscriminately; any support access is explicit, time-boxed and audited. *Changed 2026-12-10 (D-49, Igor Lisboa): a platform administrator opens one company at a time and does everything in it at owner level (AUTH-030). Each opening and leaving is audited with the administrator as actor. The time box is a PROPOSAL, pending Beatriz; the session idle timeout applies until then.* *Added 2026-12-30 (D-220, Igor): the administrator also reads the emails the platform sent, without opening the company; each reading is audited in it ([NTF-020](../modules/notifications.md)).*
- **SEC-011** End-client and lead data have a recorded purpose and legal basis; opt-out is respected ([CRM-007](../modules/crm-prospecting.md)).
- **SEC-012** Periodic backup restore tests. *Not checked by a test: it is a task for people (DLV-091).*
- **SEC-013** Data sent to AI providers follows per-client isolation and minimization; provider terms must not allow training on it. PROPOSAL for the last part. *No data goes to an AI provider yet: the only one is simulated and runs on our server. The CRM draft leaves out the lead's name and contact fields (CRM-020).*
- **SEC-014** Never collect or store social network passwords. *Changed 2026-12-15 by D-80: no password of a social network or of any other tool (ads, analytics, design, site or store tools) is asked for or stored anywhere, and there is no "Logins e Senhas" page. Client people use their own login.*
- **SEC-015** Uploaded files are validated (type, size) and served from an isolated domain or with safe content headers. PROPOSAL. *Not built: there are no uploads (D-106).*
- **SEC-016** Audit events are append-only; no user, including the owner, can edit or delete them. PROPOSAL.
- **SEC-017** The client wall: a person sees only the clients they have access to, on every screen, list, count, search, notification, export and link. Owners see all clients of their organization. Another client's data is answered as not found, never as forbidden, and every screen is covered by a test (decided 2026-11-16, "chinese wall"). *Exception (D-49, 2026-12-10): a platform administrator may open one company at a time and see all of it (AUTH-030). Every other person keeps the wall, and the opening is audited (SEC-010). Pending Beatriz's confirmation.* *Note 2026-12-15 (D-62, D-63): the wall also covers the chats (messages, counts and their notifications) and the approval links (the link panel, link history and access log list only clients the person can see; a link opens only its own client).* *Note 2026-12-29: the focus client (NAV-026) and campaigns (CLI-025) follow the wall; a client chosen in focus mode is looked up again on every request.*

### Approval links without login (D-61, D-62)

- **SEC-018** An approval link token MUST be random from a secure source (at least 128 bits, PROPOSAL) and MUST be looked up by its hash. So the team can copy the active link again (G-09), the token MUST also be kept encrypted at rest, with the same key handling as the authenticator secret (SEC-005, TD-S11); the plain token MUST NOT be stored or logged. (D-62; G-09, G-29 Claude's calls; pending Beatriz's confirmation.) *Built 2026-12-18 (DLV-040): the lookup is by SHA-256 hash; the token is 256 random bits; it is stored with the Fernet field of the MFA secret (`apps/portal/models.py`, `apps/portal/links.py`); a test reads the raw row and finds neither the plain token nor a plain copy.*
- **SEC-019** Every request with a link token MUST be checked on the backend: the link exists, is not revoked and has not expired ([POR-020](../modules/client-portal.md)). Revoking takes effect at once. An unknown, expired or revoked token gets the same "no longer valid" page, so nothing can be learned by guessing ([POR-021](../modules/client-portal.md)).
- **SEC-020** A no-login link grants access to one client's review page only ([POR-018](../modules/client-portal.md)). It is not a sign-in and opens nothing else. Every post or message ID used through the link MUST be checked against the link's client (no IDOR, SEC-008). When the client needs a login, the link adds no rights: the signed-in person's own access decides (SEC-017). (G-10 Claude's call.)
- **SEC-021** The evidence of a link decision (typed name, date and time, IP address, device and browser, link and version; [POR-017](../modules/client-portal.md)) and every link access (date and time, IP address, device and browser, typed name when given) MUST be recorded append-only, like audit events (SEC-016). Only the owner and the client's account managers may see them. They are personal data (SEC-024). (D-61, D-62.) *Built 2026-12-18 (DLV-041): every valid opening is one row in `approval_link_accesses`, and the model refuses to save a change to a row (`apps/portal/models.py`); the team sees them on the client record (G-73).*
- **SEC-022** Link pages and link actions SHOULD be rate limited per IP address and per link, and SHOULD be served with `Referrer-Policy: same-origin` and `X-Robots-Tag: noindex`, so the token does not leak off the site, the page is not indexed, and the link page's own POSTs pass the CSRF check (D-154, answer 1A, 2026-12-28; it was `no-referrer` until then, which made Chromium refuse those POSTs with a 403). PROPOSAL. *Built 2026-12-18 (DLV-041): the link page counts visits per address (60) and per link (300) in 15 minutes in the shared throttle table (`apps/accounts/throttle.py`, `apps/portal/link_views.py`, G-74); the three headers, and `Cache-Control: no-store` (G-75). Changed 2026-12-28 (D-154): `same-origin` on the link pages only, set in `apps/portal/link_views.py` (`_secured`); tests `apps/portal/tests/test_link_access.py` and `apps/portal/tests/test_review_page.py` (`LinkPageCsrfTests`: the page is sent same-origin, a POST from it with its token is recorded, a POST without the token gets 403).* *2026-12-29 (D-177): the "seen" messages of the review page have their own limit per address, 200 in 15 minutes, and need a valid link of a client that allows approval without login.*

### Accounts and personal data (D-80, D-76)

- **SEC-023** Nobody sets a password for another person. Every new account (team member, client person, company owner, first platform administrator) gets an activation email with a single-use link to set its own password, like "forgot password". Link validity and screens: [AUTH](../modules/auth-organization.md) (7 days, PROPOSAL; G-26). (D-80, Igor Lisboa's own rule, 2026-12-15; pending Beatriz's confirmation.)
- **SEC-024** The personal data added on 2026-12-15 (phone, birthday as day and month only, job title and notes on team and client people profiles; typed name, IP address and device on link decisions and link accesses) MUST be listed in [docs/data-types.md](../../docs/data-types.md) with a suggested legal basis, and MUST NOT hold real personal data before the lawyer confirms the bases (D-45 lawyer gate, D-17). Client people never see team phones or birthdays (G-24). (D-76; G-28 Claude's call.)

## Acceptance criteria

- [ ] Test suite for isolation between tenants and between clients of the same tenant.
- [ ] A direct API call without permission is denied.
- [ ] A backup restore has been performed and documented.
- [ ] A link token is looked up by hash and kept only encrypted (never plain); an unknown, expired or revoked token gets the same page (SEC-018, SEC-019).
- [ ] A no-login link cannot open another client's post or message by changing an ID (SEC-020).

## Open decisions

- SocialMind simplification decided 2026-12-15: D-61, D-62, D-63, D-76, D-80 ([plan](../planning/simplification-socialmind.md) sections 3 and 4). Pending Beatriz's confirmation.
- Approval link Copy after creation (SEC-018): decided 2026-12-15 by Claude's call G-29: encrypted plus hash, same key handling as the authenticator secret. Steerable.
- D-17 Legal bases per data type, retention policy, MFA per role.
