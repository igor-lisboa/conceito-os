---
id: por
status: partially-implemented
phase: MVP (approvals, review page, approval link, chats) / P2 (rest)
version: 1.4
updated: 2026-12-15
---

# Client portal

An application inside the same product, in a separate and simple environment.

## Today (built, before the 2026-12-15 decisions)

The portal needs a sign-in with portal access (`apps/portal/views.py`). It lists only the client's pieces in client review, and a piece's page shows the latest version, the client-stage approval history, the approval count (POR-011) and an approve / request changes form with a comment. It also shows comments, but **only those written by people with the client role**: the team's replies never reach the client, so there is no real conversation. The chats (POR-024) replace that comment view. There is no approval link, no Approved tab, no calendar toggle and no network filter on the approvals page yet.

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

- **POR-013** The same review page serves signed-in client people and the approval link (POR-018), and works on a 360 px wide screen (POR-007). It MUST show (layout PROPOSAL accepted with D-52; pending Beatriz's confirmation):
  - a greeting with the **agency's** name (and its logo once the agency can set one, PROPOSAL), never the platform's brand;
  - a counter of posts waiting for approval;
  - two tabs: Waiting (n) and Approved;
  - a list / calendar toggle;
  - a network filter (chips), with "Clear filters" shown only when a filter is set;
  - for each post, what POR-012 lists, with a friendly date (e.g. "Tomorrow, Thu 17 Dec"; format PROPOSAL);
  - two large buttons per waiting post: "Request adjustment" and "Approve".
- **POR-014** "Approve" records an approval of the current version; the approval rule ([PRO-022](production-approval.md)) decides when the post is approved. "Request adjustment" MUST ask for a message; the message goes into the post chat (POR-024) and the post goes to the adjustment column ([PRO](production-approval.md)). (G-11 Claude's call; pending Beatriz's confirmation.)
- **POR-028** The review page and the link page MUST have the five states: empty ("No post is waiting for you. New posts will appear here."), loading, success (e.g. "Thank you! Your decision was recorded."), recoverable error (the decision or message is kept so it can be sent again), and forbidden / not valid (POR-021).

### Approval without login (D-61)

- **POR-015** When the client's "Allow approval without login" setting is on ([CLI](clients-briefing.md)), the approval rule is fixed at one approval: the first approval approves the post. Anyone holding the valid link may open the review page, approve, request an adjustment and write in the chats. (D-61, Igor Lisboa's own rule, 2026-12-15; pending Beatriz's confirmation.)
- **POR-016** The link page MUST ask for the person's name before their first approval, adjustment request or chat message. The browser remembers it. The name is evidence, not identity, and is shown with the label "via link". (G-08 Claude's call; pending Beatriz's confirmation.)
- **POR-017** Every decision made through the link MUST record: the typed name, date and time, IP address, device and browser, the link used and the approved version. It is kept in case a question is raised later. Storage and access rules: [SEC-021](../technical/security-privacy.md). (D-61; G-08.)
- **POR-018** A link without login MUST show only that client's review page: the posts waiting for approval and the approved ones (tabs, list and calendar, network filter), the post chat and the general chat. It MUST NOT show the briefing, brand X-ray, reports, files, finance, other portal sections or any other client. (G-10 Claude's call; security rule [SEC-020](../technical/security-privacy.md).)

### Approval link (D-62)

- **POR-019** Each client has at most one active approval link. The owner and the client's account managers can copy, revoke or regenerate it; regenerating revokes the old one. The link panel sits on the team's Approvals screen, listing only the clients the person can see (SEC-017; placement PROPOSAL). (G-09 Claude's call; pending Beatriz's confirmation.)
- **POR-020** When the client's "Approval link expires" setting is off, the link does not expire. When it is on, the link expires the set number of days after it was created: 30 by default, editable per client from 1 to 365 ([CLI](clients-briefing.md)). A change to the number applies to the active link, counted from its creation date (PROPOSAL). (D-62, Igor Lisboa's own rule, 2026-12-15; G-09.)
- **POR-021** An expired, revoked or unknown link MUST show one friendly page: "This link is no longer valid. Please ask your agency for a new one." It shows no content and does not say which of the three it is. (G-09.)
- **POR-022** The team MUST be able to see the client's link history (each link: created, expired or revoked, and by whom) and each link's access log (date and time, IP address, device and browser, and the typed name when one was given). Visible to the owner and the client's account managers. (D-62; G-09.)
- **POR-023** When "Allow approval without login" is off, the link MUST show content only after the person signs in. A signed-in person without access to that client gets "not found" (SEC-017). The client's configured rule applies (any, all or minimum N; PRO-022). (D-62.)

### Chats (D-63)

- **POR-024** Each post has a chat (the Feedbacks tab on the team side, [PRO](production-approval.md)) and each client has one general chat. Both are read and written by the client's people (signed in or through the link) and by the team members who can see that client (SEC-017). Messages are text and links only. The author may edit or delete their own message (like D-30). Internal notes stay separate and MUST NOT appear in the portal or on the link page. New messages notify the other side ([NTF](notifications.md)). This replaces today's client-only comment view. (D-63, answer 12B by Igor Lisboa, 2026-12-15; G-11 Claude's call; pending Beatriz's confirmation.)
- **POR-025** A chat message written through the link is stored with the typed name and the "via link" label (POR-016), not as a user account.

### Real time and views (D-64, D-55)

- **POR-026** The chats and the approval progress on the review page MUST refresh without reloading the page, every `REALTIME_POLL_SECONDS` seconds (default 5). With 0 the page tries a live connection and falls back to polling. The mechanism is in [ARC-017 to ARC-019](../technical/architecture.md). (D-64, answer 13A; G-12 Claude's call.)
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

## Evidence

- Portal screens and hidden internal data: `apps/portal/tests/test_views.py` (covers the signed-in portal as built before 2026-12-15; the client-only comment view is built; to change per D-63).
- Nothing from POR-012 to POR-028 is built yet.
