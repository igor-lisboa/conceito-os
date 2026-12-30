---
id: ucr
status: in-progress
phase: MVP
version: 1.5
updated: 2026-12-30
---

# Use cases by kind of user

Every use case the product has today, and who can finish it. The [journey and use cases](02-journey-use-cases.md) page describes the whole vision, later phases included; this page lists only what is built. The rules behind the answers are in [roles and permissions](01-roles-permissions.md); if the two disagree, that is an error to report.

## How to read it

- **yes**: the person can finish it. **no**: the server refuses it, and nothing changes. **–**: the case does not exist for that person.
- "Manager" is an account manager; "Manager + CRM" is one an owner gave CRM access to. "Platform admin" is a superuser who opened the company (D-49). "Link visitor" is somebody with a client's approval link and no sign-in. "Visitor" has nothing.
- Everyone on the team is tried on a client and a post that are theirs, unless the case says otherwise. Another client's or company's data is refused to all (PRM-003, PRM-012).

## How it is tested

A refusal is an answer of 302, 403 or 404; the approval link, which has one page, answers 400 with the reason.

- **UCR-T01** The tests MUST read the tables below and try every "yes" and "no" on the real routes, one test class per kind of user: `apps/core/tests/use_cases/test_by_role.py`. A "yes" passes only when the page opens or the change is in the database; a "no" passes only when the page is refused and the database is the same.
- **UCR-T02** Every route MUST belong to a use case, or be listed with a reason in `apps/core/tests/use_cases/cases.py`. A new route without one fails the tests.
- To add a use case: a row here first, then how it is done in `cases.py`.
- Buttons, drags and phone screens are tested in a real browser in `e2e/`, for the main flows only.

## Signing in and the person's own account

| ID | Use case | Owner | Manager | Manager + CRM | Creative | Freelancer | Client | Link visitor | Visitor | Platform admin |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| UCR-001 | Open the public home page | yes | yes | yes | yes | yes | yes | yes | yes | yes |
| UCR-002 | Open the sign-in page | – | – | – | – | – | – | yes | yes | – |
| UCR-003 | Open one's own account | yes | yes | yes | yes | yes | yes | no | no | yes |
| UCR-004 | Change one's own name | yes | yes | yes | yes | yes | yes | no | no | yes |
| UCR-005 | Change one's own profile in the company (job title, phone, notes) | yes | yes | yes | yes | yes | yes | no | no | – |
| UCR-006 | Download one's own data | yes | yes | yes | yes | yes | yes | no | no | yes |
| UCR-007 | Turn on two-step sign-in | yes | yes | yes | yes | yes | yes | no | no | yes |
| UCR-008 | Open the notifications | yes | yes | yes | yes | yes | yes | no | no | yes |
| UCR-009 | Mark all notifications as read | yes | yes | yes | yes | yes | yes | no | no | yes |
| UCR-010 | Choose which notifications to receive | yes | yes | yes | yes | yes | yes | no | no | yes |
| UCR-011 | Ask for a new password | yes | yes | yes | yes | yes | yes | yes | yes | yes |
| UCR-012 | Open the contact page | yes | yes | yes | yes | yes | yes | yes | yes | yes |

## The company and its team

| ID | Use case | Owner | Manager | Manager + CRM | Creative | Freelancer | Client | Link visitor | Visitor | Platform admin |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| UCR-020 | Open the home page of the workspace | yes | yes | yes | yes | yes | no | no | no | yes |
| UCR-021 | See the team | yes | no | no | no | no | no | no | no | yes |
| UCR-022 | Invite a person | yes | no | no | no | no | no | no | no | yes |
| UCR-023 | Change a person's role and clients | yes | no | no | no | no | no | no | no | yes |
| UCR-024 | Change another person's profile | yes | no | no | no | no | no | no | no | yes |
| UCR-025 | Remove a person's access | yes | no | no | no | no | no | no | no | yes |
| UCR-026 | Give access back to a removed person | yes | no | no | no | no | no | no | no | yes |
| UCR-027 | Anonymize a removed person | yes | no | no | no | no | no | no | no | yes |
| UCR-028 | Download another person's data | yes | no | no | no | no | no | no | no | yes |
| UCR-029 | Give or take CRM access | yes | no | no | no | no | no | no | no | yes |
| UCR-030 | Change the company settings | yes | no | no | no | no | no | no | no | yes |
| UCR-031 | Read the audit log | yes | no | no | no | no | no | no | no | yes |
| UCR-032 | See every company on the platform | no | no | no | no | no | no | no | no | yes |
| UCR-033 | Create a company | no | no | no | no | no | no | no | no | yes |
| UCR-034 | See the design guide | no | no | no | no | no | no | no | no | yes |
| UCR-285 | See the emails the platform sent | no | no | no | no | no | no | no | no | yes |
| UCR-286 | Open one email, its history and its openings | no | no | no | no | no | no | no | no | yes |
| UCR-287 | Send an email again | no | no | no | no | no | no | no | no | yes |

## Clients

| ID | Use case | Owner | Manager | Manager + CRM | Creative | Freelancer | Client | Link visitor | Visitor | Platform admin |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| UCR-040 | See the client list (own clients only) | yes | yes | yes | yes | yes | no | no | no | yes |
| UCR-041 | Open the page of a client they work on | yes | yes | yes | yes | yes | no | no | no | yes |
| UCR-042 | Open the page of a client they do not work on | yes | no | no | no | no | no | no | no | yes |
| UCR-043 | Add a client | yes | yes | yes | no | no | no | no | no | yes |
| UCR-044 | Edit a client's record and approval rule | yes | yes | yes | no | no | no | no | no | yes |
| UCR-045 | Add or change a client's social network accounts | yes | yes | yes | no | no | no | no | no | yes |
| UCR-046 | Edit the Administrative tab (plan, fee, contract) | yes | no | no | no | no | no | no | no | yes |
| UCR-047 | Copy, replace or revoke the approval link | yes | yes | yes | no | no | no | no | no | yes |
| UCR-048 | Open the brand X-ray | yes | yes | yes | yes | yes | no | no | no | yes |
| UCR-049 | Edit the brand X-ray | yes | yes | yes | yes | no | no | no | no | yes |
| UCR-050 | Add an action to the X-ray plan | yes | yes | yes | yes | no | no | no | no | yes |
| UCR-051 | Change the status of an X-ray action | yes | yes | yes | yes | no | no | no | no | yes |
| UCR-052 | Delete an X-ray action | yes | yes | yes | yes | no | no | no | no | yes |
| UCR-053 | Add a link to the client's library | yes | yes | yes | yes | no | no | no | no | yes |
| UCR-054 | See a client's campaigns | yes | yes | yes | yes | yes | no | no | no | yes |
| UCR-055 | Open a campaign | yes | yes | yes | yes | yes | no | no | no | yes |
| UCR-056 | Add a campaign | yes | yes | yes | yes | no | no | no | no | yes |
| UCR-057 | Edit a campaign | yes | yes | yes | yes | no | no | no | no | yes |
| UCR-058 | Delete a campaign | yes | yes | yes | yes | no | no | no | no | yes |
| UCR-059 | Restore a deleted campaign | yes | yes | yes | no | no | no | no | no | yes |
| UCR-060 | Write in the campaign's team chat | yes | yes | yes | yes | yes | no | no | no | yes |
| UCR-061 | Read new messages of the campaign chat | yes | yes | yes | yes | yes | no | no | no | yes |
| UCR-062 | Edit one's own campaign message (1 minute) | yes | yes | yes | yes | yes | no | no | no | yes |
| UCR-063 | Delete one's own campaign message | yes | yes | yes | yes | yes | no | no | no | yes |
| UCR-064 | Open the general chat with the client | yes | yes | yes | yes | yes | no | no | no | yes |
| UCR-065 | Write to the client in the general chat | yes | yes | yes | yes | yes | no | no | no | yes |
| UCR-066 | Read new messages of the general chat | yes | yes | yes | yes | yes | no | no | no | yes |
| UCR-067 | Edit one's own general message (1 minute) | yes | yes | yes | yes | yes | no | no | no | yes |
| UCR-068 | Delete one's own general message | yes | yes | yes | yes | yes | no | no | no | yes |
| UCR-069 | Make a client inactive | yes | no | no | no | no | no | no | no | yes |

## Posts, board and calendar

| ID | Use case | Owner | Manager | Manager + CRM | Creative | Freelancer | Client | Link visitor | Visitor | Platform admin |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| UCR-080 | See the list of posts | yes | yes | yes | yes | yes | no | no | no | yes |
| UCR-081 | See the board | yes | yes | yes | yes | yes | no | no | no | yes |
| UCR-082 | See the calendar of a client | yes | yes | yes | yes | yes | no | no | no | yes |
| UCR-083 | Open a post assigned to them | yes | yes | yes | yes | yes | no | no | no | yes |
| UCR-084 | Open a post of the same client that is assigned to somebody else | yes | yes | yes | yes | no | no | no | no | yes |
| UCR-085 | Open the edit page of a post | yes | yes | yes | yes | yes | no | no | no | yes |
| UCR-086 | Compare two versions of a post | yes | yes | yes | yes | yes | no | no | no | yes |
| UCR-087 | Follow who already approved | yes | yes | yes | yes | yes | no | no | no | yes |
| UCR-088 | Create a post | yes | yes | yes | yes | no | no | no | no | yes |
| UCR-089 | Edit the information of a post | yes | yes | yes | yes | yes | no | no | no | yes |
| UCR-090 | Change the media link of a post | yes | yes | yes | yes | yes | no | no | no | yes |
| UCR-091 | Save a new version of the text | yes | yes | yes | yes | yes | no | no | no | yes |
| UCR-092 | Change the planned date, with a reason | yes | yes | yes | yes | yes | no | no | no | yes |
| UCR-093 | Move a card between work columns | yes | yes | yes | yes | yes | no | no | no | yes |
| UCR-094 | Move a card into client approval | yes | yes | yes | no | no | no | no | no | yes |
| UCR-095 | Move a card into adjustment by hand, with a reason | yes | yes | yes | no | no | no | no | no | yes |
| UCR-096 | Send a post to internal review | yes | yes | yes | yes | yes | no | no | no | yes |
| UCR-097 | Approve internally and send to the client | yes | yes | yes | no | no | no | no | no | yes |
| UCR-098 | Send a post back from internal review | yes | yes | yes | no | no | no | no | no | yes |
| UCR-099 | Record an approval the client gave outside the system | yes | yes | yes | no | no | no | no | no | yes |
| UCR-100 | Schedule an approved post | yes | yes | yes | no | no | no | no | no | yes |
| UCR-101 | Cancel a schedule | yes | yes | yes | no | no | no | no | no | yes |
| UCR-102 | Mark a post as published | yes | yes | yes | no | no | no | no | no | yes |
| UCR-103 | Undo a publication mark | yes | yes | yes | no | no | no | no | no | yes |
| UCR-104 | Record a publishing failure | yes | yes | yes | no | no | no | no | no | yes |
| UCR-105 | Duplicate a post | yes | yes | yes | yes | no | no | no | no | yes |
| UCR-106 | Delete a post | yes | yes | yes | yes | yes | no | no | no | yes |
| UCR-107 | See deleted posts | yes | yes | yes | no | no | no | no | no | yes |
| UCR-108 | Restore a deleted post | yes | yes | yes | no | no | no | no | no | yes |
| UCR-109 | Write an internal note on a post | yes | yes | yes | yes | yes | no | no | no | yes |
| UCR-110 | Edit one's own note | yes | yes | yes | yes | yes | no | no | no | yes |
| UCR-111 | Delete one's own note | yes | yes | yes | yes | yes | no | no | no | yes |
| UCR-112 | Write to the client in the post chat | yes | yes | yes | yes | yes | no | no | no | yes |
| UCR-113 | Read new messages of the post chat | yes | yes | yes | yes | yes | no | no | no | yes |
| UCR-114 | See the approvals page | yes | yes | yes | yes | yes | no | no | no | yes |
| UCR-115 | Open the board column settings | yes | no | no | no | no | no | no | no | yes |
| UCR-116 | Add, rename, move or remove a board column | yes | no | no | no | no | no | no | no | yes |
| UCR-117 | Edit a post assigned to somebody else | yes | yes | yes | yes | no | no | no | no | yes |
| UCR-118 | Start focus mode on one client (needs more than one client) | yes | – | – | – | – | no | no | no | yes |

## Tasks

| ID | Use case | Owner | Manager | Manager + CRM | Creative | Freelancer | Client | Link visitor | Visitor | Platform admin |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| UCR-130 | Create a task for a client | yes | yes | yes | yes | yes | no | no | no | yes |
| UCR-131 | Edit a task given to them | yes | yes | yes | yes | yes | no | no | no | yes |
| UCR-132 | Mark a task given to them as done | yes | yes | yes | yes | yes | no | no | no | yes |
| UCR-133 | Delete a task given to them | yes | yes | yes | yes | yes | no | no | no | yes |
| UCR-134 | Mark a client's task that is not theirs as done | yes | yes | yes | yes | no | no | no | no | yes |
| UCR-135 | See deleted tasks | yes | yes | yes | no | no | no | no | no | yes |
| UCR-136 | Restore a deleted task | yes | yes | yes | no | no | no | no | no | yes |
| UCR-137 | Mark a task without a client, given to somebody else, as done | yes | yes | yes | yes | no | no | no | no | yes |

## Onboarding and offboarding

| ID | Use case | Owner | Manager | Manager + CRM | Creative | Freelancer | Client | Link visitor | Visitor | Platform admin |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| UCR-140 | See the checklist of a client | yes | yes | yes | yes | yes | no | no | no | yes |
| UCR-141 | Tick a step | yes | yes | yes | no | no | no | no | no | yes |
| UCR-142 | Write a note on a step | yes | yes | yes | no | no | no | no | no | yes |
| UCR-143 | Add a step | yes | yes | yes | no | no | no | no | no | yes |
| UCR-144 | Hide a standard step | yes | yes | yes | no | no | no | no | no | yes |
| UCR-145 | Delete a step the team added | yes | yes | yes | no | no | no | no | no | yes |
| UCR-146 | Start offboarding | yes | no | no | no | no | no | no | no | yes |
| UCR-147 | See the standard steps of the agency | yes | no | no | no | no | no | no | no | yes |
| UCR-148 | Change the standard steps | yes | no | no | no | no | no | no | no | yes |
| UCR-149 | Read what the client answered in the briefing | yes | yes | yes | yes | yes | no | no | no | yes |

## Leads and proposals (CRM)

| ID | Use case | Owner | Manager | Manager + CRM | Creative | Freelancer | Client | Link visitor | Visitor | Platform admin |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| UCR-150 | See the lead board | yes | no | yes | no | no | no | no | no | yes |
| UCR-151 | Open a lead | yes | no | yes | no | no | no | no | no | yes |
| UCR-152 | Add a lead | yes | no | yes | no | no | no | no | no | yes |
| UCR-153 | Edit a lead | yes | no | yes | no | no | no | no | no | yes |
| UCR-154 | Move a lead to another stage | yes | no | yes | no | no | no | no | no | yes |
| UCR-155 | Turn a signed lead into a client | yes | no | yes | no | no | no | no | no | yes |
| UCR-156 | Download a lead's data | yes | no | yes | no | no | no | no | no | yes |
| UCR-157 | Anonymize a lead | yes | no | yes | no | no | no | no | no | yes |
| UCR-158 | See the leads signed or declined in a month | yes | no | yes | no | no | no | no | no | yes |
| UCR-281 | Ask for the draft of a first message | yes | no | yes | no | no | no | no | no | yes |
| UCR-282 | Change the draft of a first message | yes | no | yes | no | no | no | no | no | yes |
| UCR-283 | Approve a first message | yes | no | yes | no | no | no | no | no | yes |
| UCR-284 | Discard the draft of a first message | yes | no | yes | no | no | no | no | no | yes |
| UCR-159 | See proposals | yes | no | yes | no | no | no | no | no | yes |
| UCR-160 | Add a proposal | yes | no | yes | no | no | no | no | no | yes |
| UCR-161 | Change the status of a proposal | yes | no | yes | no | no | no | no | no | yes |
| UCR-162 | Open a proposal and its texts | yes | no | yes | no | no | no | no | no | yes |
| UCR-163 | Start a version of the proposal text from a template | yes | no | yes | no | no | no | no | no | yes |
| UCR-164 | Write the text of a draft | yes | no | yes | no | no | no | no | no | yes |
| UCR-165 | Print a text or save it as PDF | yes | no | yes | no | no | no | no | no | yes |
| UCR-166 | Record that a text was sent | yes | no | yes | no | no | no | no | no | yes |
| UCR-167 | Record the answer to a text | yes | no | yes | no | no | no | no | no | yes |
| UCR-168 | See the templates | yes | no | yes | no | no | no | no | no | yes |
| UCR-169 | Add a template | yes | no | yes | no | no | no | no | no | yes |
| UCR-183 | Change a template | yes | no | yes | no | no | no | no | no | yes |
| UCR-184 | Delete a template | yes | no | yes | no | no | no | no | no | yes |
| UCR-185 | Open the contract of a proposal | yes | no | no | no | no | no | no | no | yes |
| UCR-186 | Record the legal review of a contract template | yes | no | no | no | no | no | no | no | yes |

## Finance

| ID | Use case | Owner | Manager | Manager + CRM | Creative | Freelancer | Client | Link visitor | Visitor | Platform admin |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| UCR-170 | See the month's entries | yes | no | no | no | no | no | no | no | yes |
| UCR-171 | See the cash flow | yes | no | no | no | no | no | no | no | yes |
| UCR-172 | See the annual view | yes | no | no | no | no | no | no | no | yes |
| UCR-173 | See the categories | yes | no | no | no | no | no | no | no | yes |
| UCR-174 | Add an entry | yes | no | no | no | no | no | no | no | yes |
| UCR-175 | Edit an entry | yes | no | no | no | no | no | no | no | yes |
| UCR-176 | Mark an entry as paid | yes | no | no | no | no | no | no | no | yes |
| UCR-177 | Delete an entry | yes | no | no | no | no | no | no | no | yes |
| UCR-178 | Stop a repeating entry | yes | no | no | no | no | no | no | no | yes |
| UCR-179 | Type the opening balance | yes | no | no | no | no | no | no | no | yes |
| UCR-180 | Add a category | yes | no | no | no | no | no | no | no | yes |
| UCR-181 | Rename a category | yes | no | no | no | no | no | no | no | yes |
| UCR-182 | Archive a category | yes | no | no | no | no | no | no | no | yes |
| UCR-250 | See the invoices | yes | no | no | no | no | no | no | no | yes |
| UCR-251 | Record an invoice | yes | no | no | no | no | no | no | no | yes |
| UCR-252 | Cancel an invoice | yes | no | no | no | no | no | no | no | yes |
| UCR-253 | See the margin per client | yes | no | no | no | no | no | no | no | yes |
| UCR-254 | Write what was agreed with a client | yes | no | no | no | no | no | no | no | yes |
| UCR-255 | Set what an hour of a person costs | yes | no | no | no | no | no | no | no | yes |
| UCR-256 | Record one's own hours | yes | yes | yes | yes | yes | no | no | no | no |
| UCR-257 | Delete one's own hours | yes | yes | yes | yes | yes | no | no | no | no |

## Strategy, identity and seasonal dates

| ID | Use case | Owner | Manager | Manager + CRM | Creative | Freelancer | Client | Link visitor | Visitor | Platform admin |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| UCR-260 | Read a client's DNA | yes | yes | yes | yes | yes | no | no | no | yes |
| UCR-261 | See the research about a client | yes | yes | yes | yes | no | no | no | no | yes |
| UCR-262 | Record a fact or a hypothesis | yes | yes | yes | yes | no | no | no | no | yes |
| UCR-263 | Add a competitor | yes | yes | yes | yes | no | no | no | no | yes |
| UCR-264 | See a client's strategy | yes | yes | yes | yes | no | no | no | no | yes |
| UCR-265 | Start a new version of the strategy | yes | yes | yes | yes | no | no | no | no | yes |
| UCR-266 | Write the draft of the strategy | yes | yes | yes | yes | no | no | no | no | yes |
| UCR-267 | Approve the strategy and send it to the client | yes | yes | yes | no | no | no | no | no | yes |
| UCR-268 | Record an answer the client gave outside the platform | yes | yes | yes | no | no | no | no | no | yes |
| UCR-269 | See a client's visual identity | yes | yes | yes | yes | no | no | no | no | yes |
| UCR-270 | Write the draft of the visual identity | yes | yes | yes | yes | no | no | no | no | yes |
| UCR-271 | See the seasonal dates of a client | yes | yes | yes | yes | no | no | no | no | yes |
| UCR-272 | Say what a client does, for the suggestions | yes | yes | yes | yes | no | no | no | no | yes |
| UCR-273 | Choose a date for a client | yes | yes | yes | yes | no | no | no | no | yes |
| UCR-274 | Create the tasks of a chosen date | yes | yes | yes | yes | no | no | no | no | yes |
| UCR-275 | See all the seasonal dates and their sources | yes | yes | yes | yes | no | no | no | no | yes |
| UCR-276 | Set the days of preparation | yes | yes | yes | no | no | no | no | no | yes |
| UCR-277 | Add a date of the agency | yes | yes | yes | no | no | no | no | no | yes |
| UCR-278 | See the 30-day plan | yes | yes | yes | yes | no | no | no | no | yes |
| UCR-279 | Ask for a 30-day plan | yes | yes | yes | yes | no | no | no | no | yes |
| UCR-280 | Approve the 30-day plan and create the posts | yes | yes | yes | no | no | no | no | no | yes |

## Boosts and reports

| ID | Use case | Owner | Manager | Manager + CRM | Creative | Freelancer | Client | Link visitor | Visitor | Platform admin |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| UCR-190 | See the paid boosts | yes | yes | yes | no | no | no | no | no | yes |
| UCR-191 | Add a boost | yes | yes | yes | no | no | no | no | no | yes |
| UCR-192 | Edit a boost | yes | yes | yes | no | no | no | no | no | yes |
| UCR-193 | Delete a boost | yes | yes | yes | no | no | no | no | no | yes |
| UCR-194 | See a client's report | yes | yes | yes | yes | no | no | no | no | yes |
| UCR-195 | Enter a metric by hand | yes | yes | yes | yes | no | no | no | no | yes |

## Client portal (the client signs in)

| ID | Use case | Owner | Manager | Manager + CRM | Creative | Freelancer | Client | Link visitor | Visitor | Platform admin |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| UCR-200 | See the posts waiting for approval and the approved ones | no | no | no | no | no | yes | no | no | no |
| UCR-201 | Open a post that is waiting | no | no | no | no | no | yes | no | no | no |
| UCR-202 | Approve a post | no | no | no | no | no | yes | no | no | no |
| UCR-203 | Ask for changes, with a comment | no | no | no | no | no | yes | no | no | no |
| UCR-204 | Undo one's own approval (2 minutes) | no | no | no | no | no | yes | no | no | no |
| UCR-205 | Write in the post chat | no | no | no | no | no | yes | no | no | no |
| UCR-206 | Edit one's own message (1 minute) | no | no | no | no | no | yes | no | no | no |
| UCR-207 | Delete one's own message | no | no | no | no | no | yes | no | no | no |
| UCR-208 | Write in the general chat | no | no | no | no | no | yes | no | no | no |
| UCR-209 | Edit one's own general message (1 minute) | no | no | no | no | no | yes | no | no | no |
| UCR-210 | Delete one's own general message | no | no | no | no | no | yes | no | no | no |
| UCR-211 | Read new messages of the post chat | no | no | no | no | no | yes | no | no | no |
| UCR-212 | Read new messages of the general chat | no | no | no | no | no | yes | no | no | no |
| UCR-213 | Follow who already approved | no | no | no | no | no | yes | no | no | no |
| UCR-214 | Be recorded as having seen a post | no | no | no | no | no | yes | no | no | no |
| UCR-215 | See the calendar | no | no | no | no | no | yes | no | no | no |
| UCR-216 | See the results | no | no | no | no | no | yes | no | no | no |
| UCR-217 | See the files | no | no | no | no | no | yes | no | no | no |
| UCR-218 | See the contact page | no | no | no | no | no | yes | no | no | no |
| UCR-219 | Open a post that was not sent to the client yet | – | – | – | – | – | no | – | – | – |
| UCR-220 | Open the briefing | no | no | no | no | no | yes | no | no | no |
| UCR-221 | Send the briefing to the agency | no | no | no | no | no | yes | no | no | no |
| UCR-222 | Read a proposal or contract the team put in the portal | no | no | no | no | no | yes | no | no | no |
| UCR-223 | Read the strategy and the visual identity the agency sent | no | no | no | no | no | yes | no | no | no |
| UCR-224 | Approve the strategy or ask for changes | no | no | no | no | no | yes | no | no | no |

## Approval link (no sign-in; here "Visitor" is a person with a wrong or revoked link)

| ID | Use case | Owner | Manager | Manager + CRM | Creative | Freelancer | Client | Link visitor | Visitor | Platform admin |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| UCR-230 | Open the review page | – | – | – | – | – | – | yes | no | – |
| UCR-231 | Approve a post, with a typed name | – | – | – | – | – | – | yes | no | – |
| UCR-232 | Ask for changes, with a comment | – | – | – | – | – | – | yes | no | – |
| UCR-233 | Write in the post chat | – | – | – | – | – | – | yes | no | – |
| UCR-234 | Write in the general chat | – | – | – | – | – | – | yes | no | – |
| UCR-235 | Read new messages of the post chat | – | – | – | – | – | – | yes | no | – |
| UCR-236 | Read new messages of the general chat | – | – | – | – | – | – | yes | no | – |
| UCR-237 | Edit one's own message (1 minute, same browser) | – | – | – | – | – | – | yes | no | – |
| UCR-238 | Delete one's own message (same browser) | – | – | – | – | – | – | yes | no | – |
| UCR-239 | Edit one's own general message | – | – | – | – | – | – | yes | no | – |
| UCR-240 | Delete one's own general message | – | – | – | – | – | – | yes | no | – |
| UCR-241 | Be recorded as having seen a post | – | – | – | – | – | – | yes | no | – |
| UCR-242 | Approve a post that was not sent to the client | – | – | – | – | – | – | no | no | – |
