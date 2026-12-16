# DLV-001 decision sheet: confirm the 2026-12-15 answers

Written for: Beatriz, the product owner, to choose per number.
Status: **done 2026-12-16**. Beatriz confirmed every answer marked A (recorded) in this sheet, so all D-52 to D-89 and G-01 to G-41 are confirmed as recorded. B and C are kept for reference only.

Each number has three choices. **A** is the answer already recorded in the specs. **B** and **C** are alternatives written for this sheet, not requirements. Answer with the number and the letter, for example "1A, 2B, 17C".

Items already answered elsewhere are marked. Pros and cons are short on purpose.

## Decision rows (D-52 to D-89)

**1. D-52 MVP scope**
- A) Everything from the review is in the MVP, boosts and activation included (recorded)
  - Pro: one complete first release, matches the review
  - Con: largest first release, longest schedule
- B) Boosts and account activation move to Phase 2
  - Pro: shorter first release
  - Con: activation is needed to invite anyone
- C) Only the board and the approvals are in the MVP
  - Pro: fastest path to a working approval flow
  - Con: finance, CRM and agenda wait

**2. D-53 Sidebar**
- A) Flat list of built items, our current style (recorded)
  - Pro: no visual change to the existing design
  - Con: items appear only when built
- B) Copy SocialMind's flat list of 14 items
  - Pro: familiar to people who know SocialMind
  - Con: shows items we do not have yet
- C) Keep the grouped sidebar as it is today
  - Pro: no work
  - Con: more clicks to reach the new modules

**3. D-54 Board columns**
- A) SocialMind's 11 columns plus Publicado, editable by the owner (recorded)
  - Pro: matches the workflow people know; the agency adapts it
  - Con: owners can make the board hard to read
- B) Fixed 11 columns, not editable
  - Pro: simpler, consistent for everyone
  - Con: an agency cannot match its own process
- C) A smaller fixed set of 6 columns
  - Pro: easy to read at a glance
  - Con: loses the approval and adjustment detail

**4. D-55 Dragging cards**
- A) Free drag; a written reason for manual moves to Ajuste or Aprovado (recorded)
  - Pro: flexible, every change explained
  - Con: a reason is one more step
- B) Drag only the four manual moves of the earlier rule (D-28)
  - Pro: fewer rules
  - Con: does not match the SocialMind board people know
- C) Free drag with a reason on every move
  - Pro: full history, simple rule
  - Con: more typing on each move

**5. D-56 Networks per post**
- A) Several networks, at least one (recorded)
  - Pro: one approval covers the whole campaign
  - Con: a post with several networks may need format changes
- B) Exactly one network per post
  - Pro: simplest approval and metrics
  - Con: a campaign needs several posts
- C) Several networks, zero allowed for drafts
  - Pro: ideas can be saved before a network is chosen
  - Con: drafts without a network may be forgotten

**6. D-57 Assignees per post**
- A) At least one, several allowed, all notified (recorded)
  - Pro: shared work is visible to everyone involved
  - Con: more notifications
- B) One owner only (earlier rule)
  - Pro: clear responsibility
  - Con: no help on a post
- C) Several assignees, only the owner notified
  - Pro: fewer notifications
  - Con: others may miss their work

**7. D-58 Post date**
- A) Required at creation; a reason for every date change (recorded)
  - Pro: no undated posts; every change explained
  - Con: a reason on each change
- B) Required only when scheduling
  - Pro: quicker to create ideas
  - Con: the board shows undated posts
- C) Optional date; a reason only after approval
  - Pro: flexible before approval
  - Con: changes before approval are not explained

**8. D-59 Post form**
- A) Four-tab modal, nine formats (recorded)
  - Pro: each tab is short; the full post in one place
  - Con: more tabs to learn
- B) One long form
  - Pro: everything visible at once
  - Con: long on phones
- C) Two tabs: information, and status with feedbacks
  - Pro: fewer tabs
  - Con: media links and card text mixed with status

**9. D-60 What the client sees**
- A) Media, networks, format, date, title, caption; not card text, art reference, notes or assignees (recorded)
  - Pro: the client sees what they approve, nothing internal
  - Con: the client cannot see who is working on it
- B) The same as A, plus the assignees
  - Pro: the client knows who to call
  - Con: internal staff exposed to the client
- C) Only approved posts
  - Pro: the client sees the final result only
  - Con: nothing to approve in the portal

**10. D-61 Approval without login**
- A) Per-client checkbox; one approval approves; typed name, time, IP and device recorded (recorded)
  - Pro: quick for the client; clear evidence per decision
  - Con: anyone with the link can approve
- B) Login always required
  - Pro: strongest identity
  - Con: friction for the client
- C) No login, but a code sent to the client's email before approving
  - Pro: proves the email owner approved
  - Con: needs email to work at the moment of approval

**11. D-62 Approval link lifetime**
- A) Per client; 30 days by default, editable; history and access log kept (recorded)
  - Pro: each client gets the right window
  - Con: one more setting to manage
- B) Fixed 30 days, no setting
  - Pro: simpler
  - Con: some clients need longer
- C) Link never expires; only revocable
  - Pro: no broken links
  - Con: old links stay usable

**12. D-63 Chat**
- A) Chat per post and one general chat per client; internal notes never shown to the client (recorded)
  - Pro: conversation next to the work
  - Con: two places to look
- B) Chat per post only
  - Pro: one place per post
  - Con: no general conversation about the client
- C) One general chat per client only
  - Pro: one place per client
  - Con: discussion about one post gets lost

**13. D-64 Real time**
- A) Polling every 5 seconds by default; 0 means try websocket (recorded)
  - Pro: works on Vercel today
  - Con: updates can lag by up to 5 seconds
- B) Websocket now
  - Pro: instant updates
  - Con: needs a host that supports it, not Vercel
- C) Polling only, no setting
  - Pro: simplest
  - Con: cannot switch to live later without a change

**14. D-65 Dashboard**
- A) Today first; Mia, attention and chart blocks removed (recorded)
  - Pro: the day's work at the top
  - Con: no trends on the first screen
- B) Keep the Mia and attention blocks
  - Pro: more insight
  - Con: their numbers are not supplied yet
- C) Today plus performance charts
  - Pro: trends visible
  - Con: charts need data we do not have yet

**15. D-66 WhatsApp support button**
- A) Number in an environment variable; Igor's number first, Beatriz's later (recorded)
  - Pro: changed without a release
  - Con: the number must be set in hosting
- B) Beatriz's number now
  - Pro: correct contact from day one
  - Con: her number is not supplied yet
- C) No button until a number is supplied
  - Pro: no wrong contact
  - Con: no support during the first agency's use

**16. D-67 Client record**
- A) Three tabs: General, Social networks, Administrative; contract as link or text (recorded, built)
  - Pro: each part saved on its own
  - Con: three places to look
- B) One long page
  - Pro: one place
  - Con: long and hard to scan
- C) Two tabs: General (with networks), Administrative
  - Pro: fewer tabs
  - Con: networks and company data mixed

**17. D-68 Finance scope**
- A) SocialMind finance in the MVP, owner only (recorded)
  - Pro: the owner sees the money from the start
  - Con: more to build before go-live
- B) Finance moves to Phase 2
  - Pro: shorter first release
  - Con: the owner keeps a separate spreadsheet
- C) Owner and account managers can see finance
  - Pro: account managers see their clients' fees
  - Con: conflicts with the owner-only rule (D-38)

**18. D-69 Finance totals**
- A) Realized and Forecast side by side (recorded)
  - Pro: the gap is visible
  - Con: two columns to read
- B) Realized only
  - Pro: simple, only facts
  - Con: no outlook
- C) Forecast only
  - Pro: planning view
  - Con: no proof of what happened

**19. D-70 Finance categories**
- A) Default list by type; owner edits (recorded)
  - Pro: starts useful, adapts
  - Con: the defaults may not fit
- B) Fixed list
  - Pro: consistent reports
  - Con: no change without a release
- C) Free-text categories
  - Pro: total freedom
  - Con: reports become inconsistent

**20. D-71 Opening balance**
- A) Carried over from last month; typed to correct (recorded)
  - Pro: no re-typing
  - Con: an error carries forward
- B) Typed every month
  - Pro: each month checked
  - Con: extra work
- C) Starts at zero
  - Pro: no set-up
  - Con: the first months are wrong

**21. D-72 Team agenda**
- A) Six fixed tags, one person, done tick (recorded)
  - Pro: consistent and quick
  - Con: six tags may not fit every task
- B) Free tags
  - Pro: flexible
  - Con: no common meaning
- C) No tags
  - Pro: simplest
  - Con: loses the quick grouping

**22. D-73 Content calendar**
- A) Month grid, week and five-day views; tasks leave the calendar (recorded)
  - Pro: calendar shows posts only, clear
  - Con: tasks need the agenda
- B) Keep tasks on the calendar
  - Pro: one place for everything
  - Con: the calendar gets crowded
- C) Month view only
  - Pro: simplest
  - Con: no week planning

**23. D-74 CRM columns**
- A) Six SocialMind columns; free drag with log; "Contrato fechado" starts onboarding (recorded)
  - Pro: sales path clear; onboarding starts from the deal
  - Con: six columns to maintain
- B) Keep the five earlier stages
  - Pro: no change
  - Con: does not match SocialMind
- C) Six columns; drag forward only
  - Pro: no moving back by mistake
  - Con: mistakes need a fix path

**24. D-75 Onboarding and offboarding**
- A) Fixed default steps in four areas, plus custom steps; access steps replace login steps (recorded)
  - Pro: consistent and adaptable
  - Con: defaults may not fit every client
- B) Fully custom checklist
  - Pro: total flexibility
  - Con: every client starts from zero
- C) Fixed steps only, no custom steps
  - Pro: consistent
  - Con: cannot cover special cases

**25. D-76 People profile**
- A) Extended: job title, birthday, phone, responsibilities, notes (recorded)
  - Pro: useful for the team and the birthday feature
  - Con: more personal data to protect
- B) Minimal: name and phone
  - Pro: less personal data
  - Con: the birthday feature has no data
- C) Extended, but no birthday stored
  - Pro: less personal data than A
  - Con: the birthday celebration cannot work

**26. D-77 Access roles**
- A) Keep our roles and the client wall; show a short legend (recorded)
  - Pro: existing rules hold
  - Con: no role for a designer-only person
- B) Add a designer role
  - Pro: closer to agency practice
  - Con: a new role to test
- C) Merge creative into freelancer
  - Pro: fewer roles
  - Con: freelancers and staff get the same rights

**27. D-78 Brand X-ray**
- A) One page per client: four cards, tone of voice and action plan; replaces the briefing (recorded)
  - Pro: one place for the brand
  - Con: existing briefing data needs migration
- B) Keep the briefing and add the X-ray beside it
  - Pro: no migration
  - Con: two places for the same information
- C) X-ray only in Phase 2
  - Pro: first release shorter
  - Con: no brand view yet

**28. D-79 Paid boosts**
- A) Manual ledger in the MVP (recorded)
  - Pro: money tracked now
  - Con: typed by hand
- B) Defer to Phase 2
  - Pro: shorter first release
  - Con: boost spend untracked
- C) Import from the ad platforms in Phase 2
  - Pro: no typing
  - Con: needs platform access we do not have yet

**29. D-80 Logins and passwords**
- A) Store no network passwords; no login screen for them (recorded)
  - Pro: no secret risk
  - Con: the team uses another tool for logins
- B) Store passwords encrypted, for convenience
  - Pro: all logins in one place
  - Con: a breach exposes every account
- C) Store the login email only, and where the password is kept
  - Pro: finding accounts is easy
  - Con: the password still lives elsewhere

**30. D-81 Default onboarding steps**
- A) Current default lists are the standard; can change later (recorded)
  - Pro: usable now
  - Con: the lists may need correcting later
- B) Beatriz sends the complete lists first
  - Pro: correct from day one
  - Con: delays the feature
- C) No defaults, custom steps only
  - Pro: no assumptions
  - Con: every client starts from zero

**31. D-82 Hiding a default step per client**
- A) Per client; logged and undoable (recorded)
  - Pro: flexible and safe
  - Con: one more screen
- B) Hide globally by the owner
  - Pro: simple
  - Con: hides a step for every client
- C) Cannot hide; only add
  - Pro: no changes to standards
  - Con: unused steps stay

**32. D-83 Boost option lists**
- A) From the SocialMind screenshots (recorded)
  - Pro: ready to use
  - Con: may not fit the agency's language
- B) Free text
  - Pro: no lists to maintain
  - Con: reports cannot compare
- C) Beatriz supplies her own lists first
  - Pro: the agency's own words
  - Con: waits for her

**33. D-84 Stage colours**
- Answered by D-90 (DLV-004): Publicado `#2b5bb5`, dark values approved, one colour for the work columns.

**34. D-85 Failed publication**
- A) Goes to Ajuste with the failure message (recorded)
  - Pro: one place to fix; no extra column
  - Con: a failure and an adjustment look alike
- B) A separate Failed column
  - Pro: failures stand out
  - Con: one more column
- C) A Failed badge on the card only
  - Pro: no column change
  - Con: easy to miss

**35. D-86 Legal bases**
- Answered by D-91 (DLV-006).

**36. D-87 Birthday celebration**
- A) Fireworks for the person on their birthday; 🎂 for others (recorded)
  - Pro: a warm team feature
  - Con: may distract on a busy day
- B) 🎂 only, no fireworks
  - Pro: quieter
  - Con: less of a moment
- C) A banner only, no animation
  - Pro: accessible and calm
  - Con: less celebration

**37. D-88 Providers**
- Answered by D-92 (DLV-007).

**38. D-89 Time zones**
- A) Company time zone plus optional personal zone; full world list (recorded)
  - Pro: correct times for everyone
  - Con: a longer list to pick from
- B) Company time zone only
  - Pro: no personal setting
  - Con: remote staff see the wrong time
- C) Brazilian zones only
  - Pro: short list
  - Con: wrong for anyone outside Brazil

## Claude's calls (G-01 to G-41)

**G-01 Sidebar order**
- A) As proposed in the plan (recorded)
  - Pro: matches the workflow
  - Con: a change from today's order
- B) SocialMind's order
  - Pro: familiar
  - Con: some items do not exist yet
- C) Grouped by area
  - Pro: easy to scan
  - Con: more headings

**G-02 Column kinds**
- A) Fixed kinds: work, client approval, adjustment, approved, scheduled, published (recorded)
  - Pro: rules stay correct when columns are renamed
  - Con: a new column needs a kind
- B) No kinds; all columns manual
  - Pro: total freedom
  - Con: rules cannot be enforced
- C) Kinds only for rule columns
  - Pro: fewer decisions for the owner
  - Con: work columns have no fixed behaviour

**G-03 Manual move to Aprovado with several approvals**
- A) Written reason and the approver(s) named (recorded)
  - Pro: auditable
  - Con: a reason each time
- B) Needs every approver
  - Pro: strictest
  - Con: slows urgent work
- C) The owner decides alone
  - Pro: fast
  - Con: one person bypasses the approvers

**G-04 Who may drag into Aprovação**
- A) Owner and account manager (recorded)
  - Pro: the people who send to clients
  - Con: creatives must ask
- B) Owner only
  - Pro: tight control
  - Con: a bottleneck
- C) Any internal approver
  - Pro: spreads the work
  - Con: more hands on the client step

**G-05 Programado and Publicado**
- A) Programado asks for date and time; Publicado asks for the link (recorded)
  - Pro: each state has its proof
  - Con: extra fields to fill
- B) Date only
  - Pro: quick
  - Con: no link proof on publish
- C) Nothing asked
  - Pro: fastest
  - Con: no proof at all

**G-06 Formats**
- A) One format per post (recorded)
  - Pro: clear metrics
  - Con: a post in two formats needs two posts
- B) Several formats per post
  - Pro: flexible
  - Con: unclear which one was published
- C) Free-text format
  - Pro: any format
  - Con: no reports by format

**G-07 Assignees and the client**
- A) Client does not see assignees (recorded)
  - Pro: internal detail stays internal
  - Con: the client cannot tell who to contact
- B) Client sees assignees
  - Pro: clear contacts
  - Con: exposes staff
- C) Client sees first names only
  - Pro: a human contact
  - Con: still exposes staff

**G-08 Name on a no-login decision**
- A) Typed name asked before the first action; browser remembers it (recorded)
  - Pro: identifies the decision
  - Con: the name can be typed wrongly
- B) Asked every time
  - Pro: strongest record
  - Con: more typing
- C) Email address instead of name
  - Pro: checkable
  - Con: more personal data

**G-09 Link management**
- A) One active link per client; regenerating revokes the old one (recorded)
  - Pro: one link to track
  - Con: an old link stops working when regenerated
- B) Several links per client
  - Pro: per person links
  - Con: harder to track
- C) One active link, plus one per named person
  - Pro: tracking per person
  - Con: more complexity

**G-10 What a no-login link shows**
- A) Waiting and approved posts, in tabs, list and calendar (recorded)
  - Pro: full picture for the client
  - Con: more to build
- B) Waiting posts only
  - Pro: focused
  - Con: no record of approved work
- C) Every post of the month
  - Pro: simple
  - Con: includes work the client does not decide on

**G-11 Chat content**
- A) Text and links only (recorded)
  - Pro: simple, safe
  - Con: no pictures in the conversation
- B) Text, links and images
  - Pro: richer discussion
  - Con: more storage and checks
- C) Text only
  - Pro: simplest
  - Con: links must be pasted

**G-12 Real-time setting**
- A) Refresh every 5 seconds (recorded)
  - Pro: reasonable balance
  - Con: a short delay
- B) Every 3 seconds
  - Pro: faster
  - Con: more load
- C) Every 10 seconds
  - Pro: lighter
  - Con: slower feel

**G-13 Dashboard counters**
- A) Current counts: waiting, approved, adjustment, active clients, scheduled (recorded)
  - Pro: what the day needs
  - Con: no history
- B) Counts for a chosen period
  - Pro: trends
  - Con: adds a filter
- C) Counts since the last login
  - Pro: shows what changed
  - Con: confusing after long gaps

**G-14 Support button details**
- A) Digits with country code in a variable (recorded)
  - Pro: standard link format
  - Con: must be typed correctly
- B) Free text
  - Pro: any format
  - Con: links may break
- C) Hidden until set
  - Pro: no broken link
  - Con: no support button

**G-15 Client record fields**
- A) As listed in the plan (recorded)
  - Pro: complete company data
  - Con: long form
- B) Minimum fields only
  - Pro: quick to fill
  - Con: missing company data
- C) As listed, with CNPJ and CEP required for the owner
  - Pro: complete records
  - Con: blocks saving when unknown

**G-16 Fee to finance**
- A) Recurring entries kept 12 months ahead (recorded)
  - Pro: planning ahead
  - Con: entries to edit later
- B) Six months ahead
  - Pro: fewer entries
  - Con: shorter view
- C) Created only on request
  - Pro: no unwanted entries
  - Con: manual work each month

**G-17 Overdue status**
- A) Computed from the due date (recorded)
  - Pro: never out of date
  - Con: cannot be set by hand
- B) Set by hand
  - Pro: simple
  - Con: goes stale
- C) Computed, with a manual override
  - Pro: flexible
  - Con: override can hide real overdue

**G-18 Default categories**
- A) Receita recorrente, Caixa, Outras receitas (recorded)
  - Pro: ready to use
  - Con: may need changes
- B) Copy SocialMind's list
  - Pro: familiar
  - Con: may not fit
- C) Start empty
  - Pro: no assumptions
  - Con: set-up work

**G-19 Opening balance**
- A) Carried from last month's realized closing (recorded)
  - Pro: automatic
  - Con: errors carry forward
- B) Typed every month
  - Pro: checked each month
  - Con: work
- C) Zero
  - Pro: simplest
  - Con: wrong early months

**G-20 Agenda person**
- A) Optional; defaults to the creator (recorded)
  - Pro: quick
  - Con: unassigned tasks possible
- B) Required
  - Pro: clear owner
  - Con: more typing
- C) No person field
  - Pro: simplest
  - Con: no accountability

**G-21 Calendar filters**
- A) Client filter (recorded)
  - Pro: focused view
  - Con: few filters
- B) Client and network
  - Pro: more control
  - Con: more to build
- C) None
  - Pro: simplest
  - Con: long calendars

**G-22 CRM stage mapping**
- A) New → Entrar em contato; contacted → Frio; meeting → Morno; won → Contrato fechado; lost → Declinou (recorded)
  - Pro: matches SocialMind's stages
  - Con: existing records need mapping
- B) Keep the five earlier stages
  - Pro: no migration
  - Con: no match to SocialMind
- C) Rename only, no re-mapping
  - Pro: keeps history
  - Con: stage meanings may shift

**G-23 Onboarding start**
- A) Automatic at client creation; offboarding started by the owner (recorded)
  - Pro: nothing forgotten
  - Con: a checklist starts for every new client
- B) Started manually
  - Pro: control
  - Con: forgotten starts
- C) Both manual
  - Pro: full control
  - Con: forgotten offboarding

**G-24 Birthday stored**
- A) Day and month only, no year (recorded)
  - Pro: less personal data
  - Con: no age
- B) Full date
  - Pro: complete
  - Con: more personal data
- C) No birthday field
  - Pro: no personal data
  - Con: no celebration

**G-25 Boost access**
- A) Owner and the client's account managers (recorded)
  - Pro: people who run the client see their boosts
  - Con: more people with access
- B) Owner only
  - Pro: tight
  - Con: account managers blind to their boosts
- C) All team
  - Pro: open
  - Con: spend visible to everyone

**G-26 Activation link validity**
- A) 7 days (recorded)
  - Pro: time to act
  - Con: a forgotten invite expires
- B) 3 days
  - Pro: safer
  - Con: may expire before use
- C) 14 days
  - Pro: forgiving
  - Con: longer window for a stolen link

**G-27 X-ray field mapping**
- A) Objective → Objective, audience → Persona, competitors → Competition analysis, tone → Tone of voice, notes → Diagnosis (recorded)
  - Pro: existing text kept
  - Con: notes may not fit "Diagnosis"
- B) Keep briefing fields as they are
  - Pro: no migration
  - Con: no X-ray structure
- C) New empty cards
  - Pro: clean start
  - Con: existing briefing text lost from view

**G-28 Personal data added**
- A) IP and device on link decisions; phone and birthday on profiles (recorded)
  - Pro: proof of approval
  - Con: more personal data to protect
- B) IP only on link decisions
  - Pro: less data
  - Con: device proof lost
- C) None of the new personal data
  - Pro: no new protection work
  - Con: weaker evidence of approval

**G-29 Copying a link again**
- A) Token kept as a hash for lookup, and encrypted for copying (recorded)
  - Pro: copy works, hash protects lookup
  - Con: two copies to protect
- B) Hash only; no copy
  - Pro: safest
  - Con: a lost link must be regenerated
- C) Encrypted only
  - Pro: simple
  - Con: a database leak exposes the links

**G-30 Who edits approval settings**
- A) Owner and account managers, in their own section (recorded)
  - Pro: the people who run the client decide
  - Con: a section to build
- B) Owner only
  - Pro: tight
  - Con: account managers wait for the owner
- C) Account managers only
  - Pro: quick
  - Con: the owner loses control

**G-31 Inactive and archived**
- A) One concept: inactive means archived; the switch restores it (recorded)
  - Pro: one thing to understand
  - Con: no "paused" state
- B) Separate statuses
  - Pro: more precise
  - Con: more to explain
- C) Inactive without archive
  - Pro: data stays visible
  - Con: lists get crowded

**G-32 Column colours**
- A) Each non-work column has a colour by kind (recorded)
  - Pro: renaming keeps the colour
  - Con: colours tied to kinds
- B) One colour per column
  - Pro: easy to tell apart
  - Con: colours change with names
- C) One colour for all
  - Pro: calm
  - Con: hard to tell apart

**G-33 Creatives and Ajuste**
- A) Creatives and freelancers may move a card from Ajuste back to work (recorded)
  - Pro: the people doing the adjustment can start it
  - Con: moves not approved by an account manager
- B) Only the account manager
  - Pro: control
  - Con: slows work
- C) Anyone
  - Pro: flexible
  - Con: no control

**G-34 Month folders**
- A) On Programado and Publicado (recorded)
  - Pro: finished work grouped by month
  - Con: only two columns
- B) On every column
  - Pro: consistent
  - Con: noisy
- C) None
  - Pro: simplest
  - Con: long lists

**G-35 Routes**
- A) Keep existing routes; new screens get new routes (recorded)
  - Pro: no broken links
  - Con: mixed naming
- B) Rename all to English
  - Pro: consistent
  - Con: broken links and bookmarks
- C) New routes only
  - Pro: no change to old ones
  - Con: same as A, stated differently

**G-36 Mandatory onboarding steps**
- A) None mandatory; progress shown as a percentage (recorded)
  - Pro: never blocks work
  - Con: steps can be skipped
- B) Required steps block completion
  - Pro: nothing skipped
  - Con: blocks work
- C) Some steps mandatory
  - Pro: key steps kept
  - Con: needs a list of which

**G-37 Boost without a client**
- A) Client required; who sees a boost depends on its client (recorded)
  - Pro: client wall holds
  - Con: agency-level boosts need a client
- B) Allow "no client"
  - Pro: agency campaigns
  - Con: visibility rule needed
- C) Allowed; owner only
  - Pro: simple
  - Con: account managers blind

**G-38 Failed publication placement**
- A) Card to Ajuste with "Publishing failed" and the reason (recorded)
  - Pro: one place to fix
  - Con: looks like an adjustment
- B) Separate Failed column
  - Pro: stands out
  - Con: one more column
- C) Email to the owner only
  - Pro: quiet
  - Con: no board signal

**G-39 Birthday time zone**
- A) The person's birthday in their own time zone (recorded)
  - Pro: correct day for the person
  - Con: depends on the zone set
- B) Company time zone
  - Pro: one rule
  - Con: wrong day for remote staff
- C) No celebration
  - Pro: no rule
  - Con: no celebration

**G-40 Time zone rule**
- A) Optional personal zone; default is the company's (recorded)
  - Pro: works with no set-up
  - Con: two zones to understand
- B) Company zone only
  - Pro: simple
  - Con: wrong times for remote staff
- C) Personal zone required
  - Pro: always right
  - Con: one more required field

**G-41 Time zone list**
- A) Full IANA list, no legacy aliases (recorded)
  - Pro: every region
  - Con: long list
- B) Brazil only
  - Pro: short
  - Con: wrong outside Brazil
- C) Eight Brazilian entries (earlier version)
  - Pro: short
  - Con: wrong for some Brazilian zones
