---
id: por
status: partially-implemented
phase: MVP (approvals, review page, approval link, chats) / P2 (rest)
version: 1.16
updated: 2026-12-23
---

# Client portal

An application inside the same product, in a separate and simple environment.

## Today (built, before the 2026-12-15 decisions)

The portal needs a sign-in with portal access (`apps/portal/views.py`). It lists only the client's pieces in client review, and a piece's page shows the latest version, the client-stage approval history, the approval count (POR-011) and an approve / request changes form with a comment. It also shows comments, but **only those written by people with the client role**: the team's replies never reach the client, so there is no real conversation. The chats (POR-024) replace that comment view. The approval link (DLV-040 to DLV-043) is built: the review page has the Waiting and Approved tabs, a list or calendar toggle and a network filter, and a link decision records the typed name and evidence. The chats are not built yet (DLV-044, DLV-045).

## Requirements

- **POR-001** Access only to the brands and work the client is authorized for.
- **POR-002** Sections: Home, Calendar, Approvals, Results, Files, Contact. MVP: Approvals (plus the minimum Home to reach them); the rest in P2. *Changed 2026-12-15 by D-52: in the MVP the Approvals section is the review page (POR-013) with the general chat (POR-024).*
- **POR-003** Approve or request an adjustment; decision history; see what POR-012 lists. *Changed 2026-12-15 by D-60 and G-11: a request for an adjustment needs a message, which goes into the post chat (POR-014).*
- **POR-004** Fill in the briefing; see approved strategy, calendar and authorized reports.
- **POR-005** Configurable notifications ([NTF](notifications.md)).
- **POR-006** MUST NOT reveal internal margins, other clients' data or confidential pricing; no access to internal management or finances.
- **POR-007** Approval on mobile in a few steps, with large buttons and readable content.
- **POR-008** A client only sees their own pieces; changing an ID in the URL exposes nothing else. This applies to the approval link too (POR-018).
- **POR-009** A client's late payment MUST NOT block the portal without an explicit contract rule and an agency decision ([FIN-005](agency-finance.md)).
- **POR-010** A portal user may approve on behalf of more than one brand only if invited to each. PROPOSAL.
- **POR-011** While a version needs more approvals (PRO-022), the portal shows the count so far ('N of M approvals so far for this version') and, for the person who already approved, that they did. It never shows who else approved. Decided by Igor Lisboa on 2026-12-09 (answer 3A), pending Beatriz's confirmation. Built: `apps/portal/views.py`, `web/templates/portal/detail.html`. *Note 2026-12-15 (D-55): who approved, who asked for changes and who has seen the post are shown to the team on the card ([PRO](production-approval.md)), not in the portal. The portal keeps counts only. With approval without login the rule is one approval (POR-015), so no count is shown there.*

### What the client sees (D-60)

- **POR-012** The portal and the approval link MUST show, for each post: media, networks, format, date, title and caption. They MUST NOT show the card text, the art reference, internal notes, the move history or the assignees. (D-60, answer 9A by Igor Lisboa, 2026-12-15; G-07 Claude's call; pending Beatriz's confirmation.)

### Review page (SocialMind style)

- **POR-013** The same review page serves signed-in client people and the approval link (POR-018), and works on a 360 px wide screen (POR-007). *Changed 2026-12-22 by D-126: Approve and Request adjustment ask for a short confirmation first ("Approve this post?"), and the client gets an undo for a few minutes after the decision. Built 2026-12-23 (UXC-30): the confirmation (`apps/portal/tests/test_decision_confirm.py`). Undo built 2026-12-23 (D-142, D-143): the window is 2 minutes after the client's decision, and only the client's own approval can be undone, and only while no other person has approved the post. A request for changes cannot be undone; it already sends the post back to production and needs a text (D-143). Link visitors get the same undo (confirmed by Igor 2026-12-23, answer 4A, D-150). Tests: `apps/portal/tests/test_undo_approval.py` (4).* It MUST show (layout PROPOSAL accepted with D-52; pending Beatriz's confirmation):
  - a greeting with the **agency's** name (and its logo once the agency can set one, PROPOSAL), never the platform's brand;
  - a counter of posts waiting for approval;
  - two tabs: Waiting (n) and Approved;
  - a list / calendar toggle;
  - a network filter (chips), with "Clear filters" shown only when a filter is set;
  - for each post, what POR-012 lists, with a friendly date (e.g. "Tomorrow, Thu 17 Dec"; format PROPOSAL);
  - two large buttons per waiting post: "Request adjustment" and "Approve".
- **POR-014** "Approve" records an approval of the current version; the approval rule ([PRO-022](production-approval.md)) decides when the post is approved. "Request adjustment" MUST ask for a message; the message goes into the post chat (POR-024) and the post goes to the adjustment column ([PRO](production-approval.md)). (G-11 Claude's call; pending Beatriz's confirmation.) *Built 2026-12-18 (DLV-044): the message of a request for changes goes into the chat in the same step (G-86).*
- **POR-028** The review page and the link page MUST have the five states: empty ("No post is waiting for you. New posts will appear here."), loading, success (e.g. "Thank you! Your decision was recorded."), recoverable error (the decision or message is kept so it can be sent again), and forbidden / not valid (POR-021).

### Approval without login (D-61)

- **POR-015** When the client's "Allow approval without login" setting is on ([CLI](clients-briefing.md)), the approval rule is fixed at one approval: the first approval approves the post. Anyone holding the valid link may open the review page, approve, request an adjustment and write in the chats. (D-61, Igor Lisboa's own rule, 2026-12-15; pending Beatriz's confirmation.)
- **POR-016** The link page MUST ask for the person's name before their first approval, adjustment request or chat message. The browser remembers it. The name is evidence, not identity, and is shown with the label "via link". (G-08 Claude's call; pending Beatriz's confirmation.)
- **POR-017** Every decision made through the link MUST record: the typed name, date and time, IP address, device and browser, the link used and the approved version. It is kept in case a question is raised later. Storage and access rules: [SEC-021](../technical/security-privacy.md). (D-61; G-08.)
- **POR-018** A link without login MUST show only that client's review page: the posts waiting for approval and the approved ones (tabs, list and calendar, network filter), the post chat and the general chat. It MUST NOT show the briefing, brand X-ray, reports, files, finance, other portal sections or any other client. (G-10 Claude's call; security rule [SEC-020](../technical/security-privacy.md).)

### Approval link (D-62)

- **POR-019** Each client has at most one active approval link. The owner and the client's account managers can copy, revoke or regenerate it; regenerating revokes the old one. The link panel sits on the team's Approvals screen, listing only the clients the person can see (SEC-017; placement PROPOSAL). (G-09 Claude's call; pending Beatriz's confirmation.) *Built 2026-12-18 (DLV-040), team side: the panel is on the client record for now (G-69); create, copy, regenerate and revoke, one POST each; the copy shows the address `/review/<token>/`, which opens the link page (DLV-041).*
- **POR-020** When the client's "Approval link expires" setting is off, the link does not expire. When it is on, the link expires the set number of days after it was created: 30 by default, editable per client from 1 to 365 ([CLI](clients-briefing.md)). A change to the number applies to the active link, counted from its creation date (PROPOSAL). (D-62, Igor Lisboa's own rule, 2026-12-15; G-09.)
- **POR-021** An expired, revoked or unknown link MUST show one friendly page: "This link is no longer valid. Please ask your agency for a new one." It shows no content and does not say which of the three it is. (G-09.) *Built 2026-12-18 (DLV-041): `apps/portal/link_views.py`, `web/templates/portal/link_invalid.html`, HTTP 404 for all four cases (unknown, revoked, expired, archived client).*
- **POR-022** The team MUST be able to see the client's link history (each link: created, expired or revoked, and by whom) and each link's access log (date and time, IP address, device and browser, and the typed name when one was given). Visible to the owner and the client's account managers. (D-62; G-09.) *Built 2026-12-18: the history (DLV-040) and the access log (DLV-041) on the client record, the latest 50 openings of the client's links (G-73).*
- **POR-023** When "Allow approval without login" is off, the link MUST show content only after the person signs in. A signed-in person without access to that client gets "not found" (SEC-017). The client's configured rule applies (any, all or minimum N; PRO-022). (D-62.)

### Chats (D-63)

- **POR-024** Each post has a chat (the Feedbacks tab on the team side, [PRO](production-approval.md)) and each client has one general chat. Both are read and written by the client's people (signed in or through the link) and by the team members who can see that client (SEC-017). Messages are text and links only. The author may edit or delete their own message (like D-30). Internal notes stay separate and MUST NOT appear in the portal or on the link page. New messages notify the other side ([NTF](notifications.md)). This replaces today's client-only comment view. (D-63, answer 12B by Igor Lisboa, 2026-12-15; G-11 Claude's call; pending Beatriz's confirmation.) *Built 2026-12-18 (DLV-044) in the `comments` table with `kind` = chat, not in the `chat_messages` table that [data-model](../technical/data-model.md) describes: an open divergence (G-82). Edit and delete of the author's own message are not built. The general chat (POR-024, DLV-045) is not built.*
- **POR-025** A chat message written through the link is stored with the typed name and the "via link" label (POR-016), not as a user account. *Built 2026-12-18 (DLV-044): the typed name and the link are kept on the message; there is no account.* *Decided 2026-12-22 (D-118, DLV-044): a link visitor may edit or delete the messages their own browser wrote through the link, on the post chat and the general chat. The browser session remembers them; another browser, a team message or another client's message is "not found". This proof of authorship is weaker than an account, and that was accepted. Built and tested in `apps/portal/tests/test_link_own_messages.py` (12 tests), with `apps/portal/link_ownership.py`.*

### Real time and views (D-64, D-55)

- **POR-026** The chats and the approval progress on the review page MUST refresh without reloading the page, every `REALTIME_POLL_SECONDS` seconds (default 5). With 0 the page tries a live connection and falls back to polling. The mechanism is in [ARC-017 to ARC-019](../technical/architecture.md). (D-64, answer 13A; G-12 Claude's call.) *Built 2026-12-18 (DLV-046) for the chat fragments only: the team's Feedbacks tab, the portal post and the review card. The approval progress is not polled yet. 0 turns polling off; the websocket is not built (G-85).*
- **POR-027** Opening a post on the review page (signed in or through the link) MUST record a view of the current version: first and last time seen, and who (the person, or the link access with its typed name). The team sees it on the card (D-55, [PRO](production-approval.md)); the client never sees who else has seen it. (D-55, answer 4B by Igor Lisboa, 2026-12-15; pending Beatriz's confirmation.)

## Screens

`/portal` — Home → Approvals (review page, POR-013) → Content detail → Approve / request adjustment → Calendar → Results → Files.

New (not built), route names PROPOSAL:

- `/review/<token>/`: the approval link page (POR-015 to POR-023). Same review page, limited to one client.
- Team side: the link panel on the Approvals screen, with link history and access log (POR-019, POR-022).

## Acceptance criteria

- [ ] A client sees only their pieces, approves or requests changes, and comments.
- [ ] The decision returns to the editor with history.
- [ ] Approval works end to end on a 360 px wide screen.
- [ ] The client never sees card text, art reference, internal notes, move history or assignees (POR-012).
- [ ] A request for an adjustment without a message is refused; with one, the message appears in the post chat (POR-014).
- [ ] With approval without login on, one link approval approves the post and records name, time, IP, device, link and version (POR-015, POR-017).
- [ ] The link page shows one client's review page only; changing an ID shows nothing of another client (POR-018, POR-008).
- [ ] An expired, revoked or unknown link shows the same "no longer valid" page (POR-021).
- [ ] With approval without login off, the link shows nothing before sign-in (POR-023).
- [ ] A team reply in the post chat is seen by the client; an internal note is not (POR-024).

## Open decisions

- SocialMind simplification decided 2026-12-15: D-52, D-55, D-60, D-61, D-62, D-63, D-64 ([plan](../planning/simplification-socialmind.md) sections 3 and 4). Pending Beatriz's confirmation.
- Claude's calls made while building DLV-040 (2026-12-18, auto mode), pending Beatriz's confirmation: G-69 the link panel sits on the client record (the Approval link section), not yet on the team's Approvals screen; DLV-048 adds the panel there. G-70 a new link replaces an expired one that was never revoked, and the replaced link is shown as revoked in the history; creating while an active link exists is refused, so the team copies it instead. G-71 the expiry is not stored: it is the link's creation date plus the client's current days (POR-020), so a change applies at once.
- Claude's calls made while building DLV-044 and DLV-046 (2026-12-18, auto mode), pending Beatriz's confirmation: G-82 the post chat is stored on the `comments` table with `kind` = chat, and internal notes keep `kind` = note. Comments written by client people are backfilled to chat. The data model describes a separate `chat_messages` table, with a general chat per client; this is an open divergence, to decide before DLV-045, which needs a message with no post. G-83 a message is not edited or deleted from the link or the portal yet; the team's edit page for its own messages is not linked from the chat. G-84 reading the chat fragment through the link does not count as a visit, but a limited link still gets 429. G-85 `REALTIME_POLL_SECONDS` (default 5; a bad value means 5) sets the polling interval; 0 turns polling off, since the websocket is not built. G-86 a request for changes posts its message to the chat in the same transaction as the decision, so a refused decision posts nothing. G-87 team and client messages notify mentions as internal notes do; the new notifications of DLV-047 are not built.
- Claude's calls made while building DLV-042 and DLV-043 (2026-12-18, auto mode), pending Beatriz's confirmation: G-76 the calendar is a list grouped by day (a 'Today' and 'Tomorrow' label, then the date), not a month grid, until Beatriz asks for the grid. G-77 a link visitor acts as a client-role actor with no user account and only that client's posts (POR-018). G-78 the link's typed name, IP, device and link id are stored on the approval row itself (`approvals`, append-only), not in a second table; the version is the approval's version. G-79 a refused decision (no typed name, empty request for changes, post no longer waiting) re-renders the page with status 400 and keeps what was typed. G-80 the browser remembers the typed name in local storage (POR-016); it is never sent by itself. G-81 a link approval counts as one approval under the one-approval rule (POR-015), whatever the client's rule is for signed-in people.
- Claude's calls made while building DLV-041 (2026-12-18, auto mode), pending Beatriz's confirmation: G-72 a valid link opens a short "being prepared" page until the review page is built (DLV-042); the page says nothing about posts. G-73 the team's access log shows the latest 50 openings of all the client's links, on the client record. G-74 the limits of POR and SEC-022 are 60 visits per network address and 300 per link in 15 minutes (PROPOSAL; to check with the load test), counted in the shared throttle table; a refused visit is not logged. A rate-limited visit gets HTTP 429 whatever the token is. G-75 the link page is served with no-store, so a shared computer does not keep it.

## Evidence

- Link cannot decide on another client's post (DLV-084; POR-008, POR-018): `apps/portal/tests/test_review_page.py::test_a_link_cannot_decide_on_another_clients_post` (ID swap through the link refused with 400, state unchanged). Test docstring cites the IDs. Full suite not re-run for this change alone; the 2026-12-23 suite of 1572 was run before it.
- Portal screens and hidden internal data: `apps/portal/tests/test_views.py` (covers the signed-in portal as built before 2026-12-15; the client-only comment view is built; to change per D-63).
- Approval links, team side (DLV-040; POR-019, POR-020, POR-022 history, SEC-018, SEC-019, DAT-016, EVT-007): `apps/portal/tests/test_approval_links.py` (19 tests: one active link, regenerate and revoke take effect at once, expired and revoked and archived and unknown tokens refused, expiry follows the client's days and the no-expiry setting, token hashed and encrypted in the table, audit without the token, owner and assigned account manager allowed, creative 403, other client 404, history on the client page). Full suite 1002 OK on SQLite; ruff clean. Not verified: PostgreSQL (not run); a browser check.
- Link page, invalid state, access log and rate limit (DLV-041; POR-017 log part, POR-021, POR-022, SEC-021, SEC-022): `apps/portal/tests/test_link_access.py` (16 tests: a valid opening is logged with the first forwarded address and the browser, each opening is a row, unknown, revoked, expired and archived links get the same 404 page, the three headers on every response, the limit per address and per link, the token never in the log or the counters, rows cannot change, owner and account manager see the log, creative refused). Full suite 1014 OK on SQLite; ruff clean. Not verified: PostgreSQL (not run); a browser check.
- Review page and link decisions (DLV-042 built, not ticked; DLV-043 done; POR-013 to POR-018, POR-023, POR-028): `apps/portal/review.py`, `apps/portal/link_views.py`, `apps/portal/views.py` (signed-in decision `portal_review_decision`), `apps/portal/forms.py` (LinkDecisionForm), `web/templates/portal/review.html`, `review_item.html`, `review_empty.html`, `link_signin.html`, the review styles in `web/static/css/app.css`. Tests: `apps/portal/tests/test_review_page.py` (20 tests: signed-in and link pages, tabs, network filter, empty state, approval needs the typed name, a refused decision keeps the typed text, one link approval records the evidence, a request for changes needs a message, the sign-in gate, a revoked link cannot decide, the no-index and no-referrer headers). Full suite 1035 OK on SQLite; ruff clean; makemigrations clean. Not verified: PostgreSQL (not run); a browser check at phone and desktop widths, which DLV-042 still needs before it is ticked.
- Post chat (DLV-044; POR-014, POR-024, POR-025): `apps/production/comments.py` (add_chat_message, chat_messages), `apps/production/models.py` (Comment.kind, typed_name, approval_link), migration `production/0015_comment_kind_and_link` (backfill of client comments to chat), `apps/portal/review.py` (decide: the request for changes posts its message), `apps/portal/views.py` (PortalCommentView, PortalChatThreadView), `apps/portal/link_views.py` (LinkChatView, LinkChatThreadView), `apps/production/views.py` (ContentChatView, ContentChatThreadView, Feedbacks tab and Status tab), templates `components/chat_thread.html`, `portal/detail.html`, `portal/review_item.html`, `production/content_edit.html`. Tests: `apps/portal/tests/test_post_chat.py` (20 tests: team and portal both see the thread, internal notes never in the portal or its fragment, another client's post is not found, the client cannot post to the team chat, a request for changes posts its message, an approval posts none, the link needs the typed name, the link message keeps the name and the link with no account, the link thread with the via-link label, the sign-in gate and a revoked link refuse the thread, polling interval in the page and 0 turning it off, the backfill). Updated: `apps/production/tests/test_post_edit.py` (2 tests moved to the chat model). Full suite 1055 OK on SQLite; ruff clean; makemigrations clean. Not verified: PostgreSQL (not run); a browser check of the chat and of the polling.
- Polling (DLV-046): `web/static/js/thread-poll.js`, the `data-poll-seconds` attribute on the body (`apps/accounts/context_processors.py` realtime_polling, `config/settings/base.py` REALTIME_POLL_SECONDS).
- General chat (DLV-045; POR-024, POR-018, POR-025): `apps/portal/models.py` (ClientChatMessage, table `chat_messages`), `apps/portal/general_chat.py`, `apps/portal/review.py` (general_chats), `apps/portal/views.py` and `apps/portal/link_views.py` (post and thread endpoints), `apps/clients/chat_views.py` (team page), `web/templates/portal/general_chat.html`, `web/templates/clients/client_chat.html`; tests `apps/portal/tests/test_general_chat.py` (18 tests). Claude's call G-88 under auto mode, pending Beatriz's confirmation: the general chat is stored in its own `chat_messages` table as the data model describes, while the post chat stays in `comments` (G-82 still open).
- Edit and delete of one's own message (POR-024), built 2026-12-21 for signed-in authors on the portal post chat and the general chat, and on the team's general chat page: `apps/portal/tests/test_chat_edit_delete.py` (11 tests). Not built: a link visitor's message (no account, so no author to check; open). The thread poll does not refresh while an edit is open (`web/static/js/thread-poll.js`).
- Review page greeting with the agency's name (POR-013, built 2026-12-21): `apps/portal/tests/test_review_greeting.py`. The width tests and the browser check are not done.
- Edit and delete of one's own message (POR-024), built 2026-12-21 for signed-in authors (`apps/portal/tests/test_chat_edit_delete.py`). Not built: a link visitor's message (no account; open).
- Not built yet: who saw a post through the link (POR-027).
