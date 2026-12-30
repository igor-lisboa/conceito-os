# Personal data in Conceito OS: types, bases and handling

Prepared for the legal review of decision D-17. Status: **adopted 2026-11-16 (answer 3A): the suggested bases below are used; the lawyer confirms them before real personal data is used.**

Decided 2026-11-16 (product owner):
- Keep everything forever. Nothing is deleted from the database (DAT-007).
- When a person asks, or a contract ends, personal data is **anonymized**: names, emails and contact fields are replaced by an anonymous marker, and the record stays (DAT-011).
- MFA stays optional for everyone (answer 5B).

Added 2026-12-15 (SocialMind simplification, D-61, D-62, D-63, D-76; G-28): rows 17 to 22. Their suggested bases are a **PROPOSAL** until the lawyer confirms them (D-45 lawyer gate, D-17); no real data of these types is entered before that ([SEC-024](../specs/technical/security-privacy.md)).

Chosen 2026-12-15 by Igor Lisboa (D-86, answers 15A to 18A), still for the lawyer to confirm: row 17 on contract performance, kept as long as the approval record and anonymized at contract end or on request; rows 20 and 21 on contract performance, with phone and birthday optional. Row 23 added for the personal time zone (D-89).

Decided 2026-12-16 (D-91, D-93, Beatriz): rows 17 and 18 rest on the client's **agreement by working with the platform**. There is no decline option and no consent screen, because clients learn how the agency operates before they start. The purpose is to show, if a complaint is raised, where an approval came from. The lawyer review was waived by Beatriz for now; go-live still needs the data-protection decision (DLV-095). Rows 20 and 21 keep D-86 (contract performance, phone and birthday optional).

Still open: the **legal basis** for the other types below. The options are listed for the lawyer to choose. The platform does not decide them.

Legal bases in Brazilian law (LGPD, art. 7): consent; legal or regulatory obligation; contract performance; legitimate interest; protection of credit; study by research bodies; exercise of rights; health; protection of life; public policy; the controller's own use. Options below use the bases that usually fit this kind of work.

## Data types

| # | Data | Where it lives | Who it is about | Suggested basis (lawyer to confirm) | Handling |
| --- | --- | --- | --- | --- | --- |
| 1 | Account: name, email, language, password (hashed) | accounts | Team members | Contract performance | Anonymize when access is removed and the person asks |
| 2 | Authenticator secret (encrypted at rest) | accounts | Team members | Contract performance (security) | Switched off on anonymization; kept encrypted |
| 3 | Team membership, role, client access | accounts, clients | Team members | Contract performance | Soft deleted; kept; the person is anonymized on request |
| 4 | Audit trail: who did what, when, and to what | core | Team members, client staff | Legal obligation or legitimate interest (accountability, SEC-007) | Append-only; the actor link points at the anonymized account |
| 5 | Sign-in attempt counters (email hash, address hash) | accounts | Anyone who tries to sign in | Legitimate interest (security) | Automatically expires after 15 minutes |
| 6 | Client contacts (names and emails of the client's team) | clients, portal | Client staff | Contract performance | Anonymize at contract end, on request |
| 7 | Brand briefing (business information, tone, audience) | clients | Client business; may name people | Contract performance | Anonymize person names at contract end; business content kept |
| 8 | Content: captions, scripts, media links, comments | production | Client and team, when named | Contract performance | Kept; mentions and author names anonymized with the person |
| 9 | Approvals (who approved, what, when) | production | Client and team staff | Contract performance; legal evidence of approval | Kept; the person is anonymized |
| 10 | Notifications (recipient, text, time) | notifications | Team and client staff | Contract performance | Kept with the records they point to |
| 11 | CRM leads: name, contact, notes | crm | Prospects who did not sign | Legitimate interest or consent (lawyer to choose) | Anonymize on request or when the prospect asks |
| 12 | Proposals: values, client name | crm | Prospects and clients | Contract performance; pre-contract steps at the person's request | Kept; the name is anonymized |
| 13 | Monthly metrics (values per platform) | reports | Client account (business data) | Contract performance | Business data; kept |
| 14 | Tasks: title, owner, due date | tasks | Team members | Contract performance | Kept; owner name anonymized with the person |
| 15 | Contracts, invoices, costs (Phase 2) | finance (planned) | Client and agency | Legal obligation (tax, accounting); contract performance | Kept as the law requires; personal fields anonymized |
| 16 | Social network connection tokens (Phase 2, encrypted) | integrations (planned) | Team members, through their accounts | Consent; contract performance | Revoked on disconnect; the token is removed from use, not from the audit trail |
| 17 | Approval link decision evidence: typed name, date and time, IP address, device and browser, link used, approved version | production, portal (planned) | Client staff, or anyone using the client's link | Agreement by working with the platform (D-93, 2026-12-16). Purpose: show from where an approval came if a complaint is raised. Replaces the D-86 basis | Kept with the approval, append-only (SEC-021); typed name and IP anonymized with the client at contract end or on request (PROPOSAL) |
| 18 | Approval link access log: date and time, IP address, device and browser, typed name when given | portal (planned) | Anyone who opens the client's link | Agreement by working with the platform (D-93, 2026-12-16). Purpose: security and proof of approval | Append-only; anonymized like row 17 (PROPOSAL) |
| 19 | Approval link history: created, expired or revoked, and by whom | portal (planned) | Team members | Contract performance (PROPOSAL) | Kept; the person is anonymized with their account |
| 20 | Team member profile: job title, phone, birthday (day and month, no year), responsibilities, notes | accounts (planned) | Team members | Contract performance, phone and birthday optional (chosen D-86; lawyer confirms) | Edited by the person and the owner; anonymized when access is removed and the person asks |
| 21 | Client people profile: job title, phone, birthday (day and month, no year), notes | accounts, clients (planned) | Client staff with a login | Contract performance, phone and birthday optional (chosen D-86; lawyer confirms) | Anonymize at contract end, on request |
| 22 | Chat messages (post chat and client general chat): text, author or typed name "via link", time | production, portal (planned) | Client and team staff, and link users | Contract performance (PROPOSAL) | Kept; author names anonymized with the person, like row 8 |
| 23 | Personal time zone (optional) | accounts (planned) | Team members and client people with a login | Contract performance (PROPOSAL, D-89) | Kept with the account; cleared when the account is anonymized |
| 24 | Emails sent by the platform: address, subject, text, result of each try | emails | Team members and client people | Contract performance (PROPOSAL) | Kept, no period decided (D-220); emptied when the person is anonymized |
| 25 | Openings of those emails: date and time, IP address, device and browser, request headers | emails | Team members and client people | Not decided: legitimate interest or consent (D-220) | Kept, no period decided; emptied when the person is anonymized |

## What the lawyer must decide, per row

- The basis in the table, or another one.
- Whether consent is needed, and how it is recorded (rows 6, 7, 11, 16).
- Any legal period that must be respected before anonymizing (rows 4, 9, 15).
- Whether IP address and device may be kept as proof of approval, and for how long before anonymizing (rows 17, 18).
- Whether birthday and phone need consent (rows 20, 21).
- Whether recording the opening of an email needs consent or only a line in the privacy notice, and for how long rows 24 and 25 are kept.
- Whether anonymizing a name in a published or sent message is enough, or the message must also be recalled (row 10).

## Rules the platform already follows

- Data is separated by organization and by client (SEC-002, SEC-017).
- Passwords are stored as hashes; authenticator secrets are encrypted at rest (SEC-005).
- Audit rows cannot be changed or deleted (SEC-016).
- Nothing is sent to a third party without a recorded human approval (CLAUDE.md invariant).
