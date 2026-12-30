---
id: prm
status: draft
phase: MVP
version: 1.20
updated: 2026-12-30
---

# Roles and permissions

Permissions apply per **agency (tenant)**, **client** and **action**. Each user only sees the clients they are assigned to, except the agency's own administrators. Technical roles do not imply any ownership stake in the business.

## Roles

| Role | Scope |
| --- | --- |
| Owner / admin | Settings, clients, team, operations, costs, audit |
| Account manager | Assigned clients |
| Creative / collaborator | Data and activities authorized by function and client |
| Invited freelancer | Only explicitly assigned tasks and files |
| End client | Restricted portal: own briefing, materials, approvals and reports |
| Platform administrator (superuser, D-49) | Creates companies; opens any one company at a time and sees and does everything in it at owner level (AUTH-030). Every opening is audited. Owners cannot create companies. Pending Beatriz's confirmation |
| SaaS administrator (future) | Technical and plan management, **without** blanket read access to tenants' private data |

## Matrix

| Resource / action | Owner/admin | Account manager | Creative/collab. | Freelancer | End client |
| --- | --- | --- | --- | --- | --- |
| Configure agency, team and plans | Full | No | No | No | No |
| View client portfolio | All in tenant | Assigned | Assigned | Assigned projects | Own space only |
| Strategic data and briefing | All | Assigned clients | Read/write, assigned | Relevant materials only | Own released data |
| Create/edit strategies | Yes | Yes | If authorized | Authorized tasks only | View published versions |
| Create post/caption, attach media | Yes | Yes | Yes, assigned | Assigned only | No (can comment) |
| Approve internally | Yes | Yes | Not by default | No | No |
| Approve/reject own client's content | Optional | Optional | No | No | Yes |
| Schedule/publish to networks | Yes | If permitted | Not by default | No | No |
| Read metrics | All | Assigned | Assigned | No (D-179) | Own accounts only |
| Prospect and move CRM | Yes | Only if an owner grants it per person (decided 2026-11-16, D-16) | Not by default | No | No |
| Prices, contracts, internal finance | Full | No (decided 2026-12-01, D-38, answer 7A; pending Beatriz's confirmation) | No | No | Own published proposals/contracts only |
| Manage credentials and integrations | Yes | Not by default | No | No | Only authorize own accounts via secure flow |
| Export/delete data | Yes, audited | Limited | No | No | Request own data per policy |
| Copy a client to another instance | No role: only the instance's transfer token, off by default ([DTR](../modules/data-transfer.md)) | No | No | No | No |

"If permitted", "not by default" and "limited, configurable" are per-member permission flags set by the owner. Their exact granularity is D-16.

## Matrix additions: SocialMind simplification (2026-12-15)

Decided 2026-12-15 (D-52 to D-80, answers by Igor Lisboa; gaps filled by Claude's calls G-NN) in the [simplification plan](../planning/simplification-socialmind.md) sections 3 and 4. Confirmed by Beatriz 2026-12-16 (DLV-001) and built since. The module specs own the behaviour; this table owns only who may do it.

"Assigned" always means the clients the person has access to (client wall, [SEC-017](../technical/security-privacy.md)). Owners see every client of their organization. The last column is a person who opens a client's approval link without signing in ([POR](../modules/client-portal.md), D-61, G-10); it is not a role.

| Resource / action | Owner/admin | Account manager | Creative/collab. | Freelancer | End client | Approval-link visitor |
| --- | --- | --- | --- | --- | --- | --- |
| Board columns: add, rename, reorder, remove, "Restore standard columns" ([PRO](../modules/production-approval.md), D-54) | Yes | No | No | No | No | No |
| Drag a card between work columns, Unset included (D-55, G-04) | Yes | Assigned | Assigned | Assigned posts only | No | No |
| Drag a card into or out of a non-work column, e.g. into Aprovação to send it to the client (G-04, PRO-035) | Yes | Assigned | No | No | No | No |
| Move a card by hand into Ajuste or Aprovado, with a written reason; a manual approval names the client approver(s) (D-55, G-03) | Yes | Assigned | No | No | No | No |
| Drag into Programado or Publicado (G-05) | Yes | Assigned, with the schedule permission | No | No | No | No |
| Approval link: copy, revoke, regenerate; see link history and access log (G-09, POR-019, POR-022). Built 2026-12-18 (DLV-040, capability `MANAGE_APPROVAL_LINKS`); the access log is DLV-041 | Yes | Assigned | No | No | No | No |
| Client approval settings: approval required, without login, rule, link expiry (D-61, D-62, G-30) | Yes | Assigned | No | No | No | No |
| Delete a post: soft delete; refused while it is scheduled or published, or when the person cannot change every open task of it; its open tasks become canceled (D-137, D-147, PRO-057). Same rule as editing a post, plus the task check. Owners and managers see the Deleted page and restore (PRO-058, answer 13A, 2026-12-28; Claude's call: managers = APPROVE_INTERNAL) | Yes | Same as editing | Same as editing | Same as editing | No | No |
| Undo the client's own approval within 2 minutes; never for a request for changes (D-142, D-143, POR-013) | — | — | — | — | Own approval only, inside the window | No undo for link visitors (D-142 answer 11B, 2026-12-28) |
| Approve or request an adjustment through the link (D-61, G-08) | — | — | — | — | Signs in instead when the client needs a login | Own link's client only, when "Allow approval without login" is ticked |
| Post chat and client general chat: read and write (D-63, G-11) | Yes | Assigned | Assigned | Assigned posts only | Own client | Own link's client only |
| Edit a chat message, up to 1 minute after sending; delete it at any time (G-11, D-118, D-168) | Own messages | Own messages | Own messages | Own messages | Own messages | Own messages, same browser |
| See deleted chat messages, on team pages (D-168, `SEE_DELETED_MESSAGES`) | Yes | No | No | No | No | No |
| Campaigns of a client: add, edit, delete (D-169, CLI-025; Claude's call, `CREATE_CONTENT`) | Yes | Assigned | Assigned | No | No | No |
| Restore a deleted campaign (D-169; Claude's call, `APPROVE_INTERNAL`) | Yes | Assigned | No | No | No | No |
| Campaign team chat: read and write (D-169, CLI-026) | Yes | Assigned | Assigned | Assigned | No | No |
| Focus mode (D-173, NAV-026): only with more than one visible client | Yes | Assigned | Assigned | Assigned | No | No |
| Internal notes on a post (D-60, D-63) | Yes | Assigned | Assigned | Assigned posts only | No | No |
| Client record, General and Social networks tabs (D-67, G-15) | Edit | Edit, assigned | View, assigned | No | No | No |
| Client record, Administrative tab: plan, fee, contract, due day (G-15, D-38) | Yes | No | No | No | No | No |
| Finance: entries, recurring entries, categories, opening balance (per currency), cash flow, annual view, finance settings (business-day country) ([FIN](../modules/agency-finance.md), D-38, D-68 to D-71, D-158) | Yes | No | No | No | No | No |
| Paid boosts ledger: view and edit ([BST](../modules/paid-boosts.md), D-79, G-25) | Yes | Assigned | No | No | No | No |
| Onboarding and offboarding: tick a step, add a note or a custom step ([ONB](../modules/proposals-contracts-onboarding.md), D-75, G-23) | Yes | Assigned | No | No | No | No |
| Start offboarding (G-23) | Yes | No | No | No | No | No |
| Standard onboarding and offboarding steps: view and edit (ONB-019, D-199, `EDIT_STANDARD_STEPS`) | Yes | No | No | No | No | No |
| Client's briefing: fill in and send, in the portal (ONB-020) | No | No | No | No | Yes, own brands | No |
| Client's briefing: read what was sent (ONB-020) | Yes | Yes, own clients | Yes, own clients | Yes, own clients | No | No |
| Proposal texts and their templates (ONB-021, `MANAGE_CRM`) | Yes | With CRM access | No | No | Only what was put in the portal, own brands | No |
| Contract texts, their templates and the legal review (ONB-021, `EDIT_CLIENT_ADMIN`) | Yes | No | No | No | Only what was put in the portal, own brands | No |
| Agency invoices, hourly cost, margin, what was agreed (FIN-031 to FIN-034, `MANAGE_FINANCE`) | Yes | No | No | No | No | No |
| Own hours (FIN-032) | Yes | Yes | Yes | Yes | No | No |
| Strategy, visual identity, research and chosen dates of a client: read and write drafts (STR-009, BRD, CAL-046, `EDIT_BRIEFING`) | Yes | Assigned | Assigned | No | No | No |
| Send a strategy or identity version; record an answer given outside the platform (STR-009, `APPROVE_INTERNAL`) | Yes | Assigned | No | No | No | No |
| Read and answer the versions sent (STR-009) | No | No | No | No | Own brands; answers when they approve | No |
| Conceito DNA: read (AI-010) | Yes | Assigned | Assigned | Assigned | No | No |
| Days of preparation and the agency's own dates (CAL-007, CAL-009, `APPROVE_INTERNAL`) | Yes | Yes | No | No | No | No |
| 30-day plan: ask for it and change it (CAL-010, `EDIT_BRIEFING`) | Yes | Assigned | Assigned | No | No | No |
| 30-day plan: approve it and create the posts (CAL-010, `APPROVE_INTERNAL`) | Yes | Assigned | No | No | No | No |
| Brand X-ray and its action plan: view and edit ([CLI](../modules/clients-briefing.md), D-78, G-27) | Yes | Assigned | Assigned | View, relevant materials only | No | No |
| Team agenda tasks: create, edit, tick done ([CAL](../modules/calendar-seasonal.md), D-72, G-20). *A task without a client that is linked to a CRM lead is hidden from creatives without CRM access, unless it is their own (D-190).* | Yes | Assigned clients and tasks without a client | Assigned clients and tasks without a client | Own tasks only: given to them or written by them (D-188) | No | No |
| Reports: open, enter results (MET-012, D-179) | Yes | Assigned | Assigned | No | Own results, in the portal | No |
| Client's list of social accounts (CLI-027, D-187) | Yes | Assigned | View, assigned | No | No | No |
| Download one's own data (SEC-009, D-101) | Own | Own | Own | Own | Own | No |
| Download another person's data, to answer their request (SEC-009, `MANAGE_TEAM`) | Yes | No | No | No | No | No |
| Download a lead's data (SEC-009, `MANAGE_CRM`) | Yes | With CRM access | No | No | No | No |
| People profile: edit ([AUTH](../modules/auth-organization.md), D-76, G-24) | Own and anyone's | Own | Own | Own | Own | No |
| People profile: view team members' phone and birthday (G-24) | Yes | Yes | Yes | Yes | No | No |
| People profile: view client people's profiles (G-24) | Yes | Assigned | Assigned | Assigned | Own | No |
| Resend an activation email (D-80, G-26) | Yes | No | No | No | No | No |
| WhatsApp support button (D-66, G-14) | Sees it | Sees it | Sees it | Sees it | No | No |
| Move a lead on the CRM board (D-74) | Yes | Only with CRM access (D-16) | No | No | No | No |
| Draft of a first message: ask, change, approve (CRM-020, `MANAGE_CRM`) | Yes | Only with CRM access (D-16) | No | No | No | No |

Notes:

- **Board column configuration is owner only.** G-02 does not say who configures columns; Claude's call on 2026-12-15 (owner only, like "Configure agency, team and plans"). PROPOSAL, steerable.
- **Agenda tasks keep today's task rule** (team roles; a freelancer sees only their own tasks). G-20 only moves tasks; it does not change who may use them. PROPOSAL reading by Claude.
- **Onboarding custom steps** follow the same people as ticking (G-23 names only ticking). PROPOSAL.
- **Account manager on the client record:** today an account manager edits clients they can see (AUTH capability `CREATE_CLIENT`); only the Administrative tab becomes owner only (G-15).

## Job functions → roles (PROPOSAL, D-20)

Use cases name job functions that are not roles. Until D-20 is settled:

| Job function | Role + flags |
| --- | --- |
| Commercial | Account manager (or owner) with CRM flag |
| Strategist | Account manager |
| Analyst | Account manager or collaborator with metrics flag |
| Creative / designer | Creative / collaborator |

## Requirements

- **PRM-001** Every permission MUST be enforced on the backend; hiding it in the UI is not enough.
- **PRM-002** Isolation by `organization_id` in the database (RLS where applicable) and by client in authorization.
- **PRM-003** Changing an ID in a URL or API call MUST NOT expose another client's or tenant's data (no IDOR).
- **PRM-004** File links MUST be signed and short-lived. *Not built: there are no stored files; media is a link (D-106).*
- **PRM-005** Network tokens MUST be encrypted; no secrets in the browser. *Not built: no network is connected yet, so there are no network tokens (DLV-210). The sign-in secrets are encrypted: `apps/accounts/tests/test_mfa_encryption.py`.*
- **PRM-006** Approvals and publishing MUST produce audit events.
- **PRM-007** Invitations MUST expire; access MUST be revocable.
- **PRM-008** Least privilege: "not by default" permissions change only through explicit owner configuration.
- **PRM-009** The UI hides unauthorized modules, and the server blocks them too.
- **PRM-010** Every permission change MUST be audited (who, what, when, before/after).
- **PRM-011** The access screen (team page) MUST show a short role legend, one line per role (D-77, answer 26A, 2026-12-15; pending Beatriz's confirmation). Built 2026-12-15 (DLV-013): `apps/accounts/tests/test_support_and_legend.py`. Wording PROPOSAL, translated in the UI:
  - Owner / admin: everything in the company, including finance, team and settings.
  - Account manager: the clients they are given; sends posts to the client and approves internally.
  - Creative / collaborator: creates and edits posts for the clients they are given.
  - Invited freelancer: only the posts and tasks assigned to them.
  - End client: their own brand's posts, approvals, chats and reports.
- **PRM-012** Every row added on 2026-12-15 MUST keep the client wall ([SEC-017](../technical/security-privacy.md)): counts, lists, chats, profiles, birthdays and notifications include only clients the person can see, and another client's data is answered as not found (G-13, G-24).
- **PRM-013** An approval-link visitor MUST reach only the link's own client, and only what G-10 lists (posts waiting for approval and approved ones, the post chat and the general chat). The rule is owned by [POR](../modules/client-portal.md); the server enforces it on every request (D-61, D-62, G-10).
- **PRM-014** Only the owner and the client's account managers MAY move a card into or out of a non-work column (Aprovação, Ajuste, Aprovado, Programado, Publicado); creatives and freelancers MAY move cards only between work columns, and from Ajuste back into a work column to do the adjustment (G-04, G-33; detail in [PRO-035](../modules/production-approval.md)). The server MUST reject any other move.
- **PRM-015** Finance (every finance page, action and the finance settings) and the client record's Administrative tab MUST be owner only (D-38, G-15). Built: the single capability `MANAGE_FINANCE`, held by the owner role only; a platform administrator acting as owner has it too (AUTH-030). Tests: `apps/core/tests/test_role_access_matrix.py`. The client approval settings are edited by the owner and the client's account managers (G-30 Claude's call, [CLI-018](../modules/clients-briefing.md)). An account manager's request for them is answered as forbidden.
- **PRM-016** Every built use case MUST have an answer for each kind of user in [use cases by kind of user](03-use-cases-by-role.md), and a test MUST try each one on the real routes, refused ones included (UCR-T01, UCR-T02). (Igor 2026-12-29.) *Built 2026-12-29: `apps/core/tests/use_cases/`.*

## Acceptance criteria

- [x] A direct API call without permission returns access denied. *Evidence 2026-12-29: `apps/core/tests/use_cases/`.*
- [x] An automated test proves a tenant A user cannot read tenant B data. *Evidence 2026-12-29: `apps/clients/tests/test_client_edit.py`, `apps/clients/tests/test_client_list.py`, `apps/accounts/tests/test_team.py`.*
- [x] An automated test proves a user cannot read a client in the same tenant they aren't assigned to. *Evidence 2026-12-29: `apps/core/tests/test_client_wall.py`.*
- [x] A freelancer only sees assigned tasks/files. *Evidence 2026-12-29: `apps/tasks/tests/test_freelancer_tasks.py`, `apps/core/tests/use_cases/`.*
- [ ] An end client never sees margins, internal prices or other clients' data.
- [ ] A test proves a creative or freelancer cannot move a card into Aprovação, Ajuste or Aprovado, even by a direct request (PRM-014).
- [ ] A test proves an account manager gets forbidden on finance and the Administrative tab, and can edit the approval settings of an assigned client only (PRM-015).
- [ ] A test proves an approval-link visitor cannot reach another client, the X-ray, reports or finance (PRM-013).
- [ ] The team page shows the role legend in English and pt-BR (PRM-011).

## Open decisions

- SocialMind simplification decided 2026-12-15: D-54, D-55, D-61 to D-63, D-66, D-67, D-68, D-72, D-74 to D-80; G-02 to G-04, G-09, G-10, G-13 to G-15, G-20, G-23 to G-27 ([plan](../planning/simplification-socialmind.md) sections 3 and 4). Pending Beatriz's confirmation. Board column configuration being owner only is Claude's call (not in G-02).
- D-16 Permission flag granularity.
- D-20 Job function → role mapping.
- D-38 Financeiro visibility: decided 2026-12-01 (answer 7A) — owner/admin only. Pending Beatriz's confirmation. Checked 2026-12-28: the code already matches (`MANAGE_FINANCE` is held by the owner only in `apps/accounts/permissions.py`; account managers get forbidden on every finance page and action, tested in `apps/core/tests/test_role_access_matrix.py`, `test_finance_is_for_the_owner_only`). The earlier 'code not yet changed' note was stale.
