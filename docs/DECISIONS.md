# Decisions

Short records of non-obvious decisions: what was decided, why, and what was rejected. Newest at the bottom. "PO" = product owner (Tunay).

## D1. Python 3.14 and Django 5.2 LTS (2026-12-05, PO approved)

- **Decision:** venv on Python 3.14 (`py -3.14 -m venv .venv`), Django 5.2 LTS.
- **Why:** Django 5.2 is supported until April 2028 and supports Python 3.14. On the development laptop `python` resolves to MSYS2's Python, which cannot install Pillow wheels.
- **Rejected:** Python 3.15 (not yet officially supported by Django 5.2); Django 6.x (CLAUDE.md fixes 5.x).

## D2. Sign-in with django-allauth: Google, or @metu.edu.tr email with verification (2026-12-05, PO decision)

- **Decision:** django-allauth. Google sign-in for any Google account; email + password only for `@metu.edu.tr` addresses, with mandatory email verification. First and last name required both ways. Every new account needs admin approval. Google credentials come from environment variables, and the Google button is hidden until they are set.
- **Why:** team members have Google accounts; university email proves membership for password accounts; approval keeps the site private either way. allauth is the mature Django solution (CLAUDE.md: do not hand-roll auth).
- **Rejected:** plain `django.contrib.auth` (no social login or verification flow).

## D3. Email is the login identifier (2026-12-05, PO approved)

- **Decision:** no username; email stored lowercase and unique.
- **Why:** the spec's registration form has no username, and Google identifies people by email.

## D4. Approval is a separate field from "active" (2026-12-05, PO approved)

- **Decision:** `approved_at`/`approved_by` on the user. Pending = not yet approved. Deactivated = approved but `is_active = False`. The admin picks the role when approving (default `member`).
- **Why:** Django's `is_active` alone cannot tell "waiting for approval" from "deactivated".

## D5. Users are managed in the app, not in Django admin (2026-12-05, PO approved)

- **Decision:** an in-app Team page (app role `admin`) approves users, changes roles (with reason) and deactivates, each writing an audit event. Django admin (`/admin/`) is for superusers only; users and audit events are read-only there.
- **Why:** Django admin cannot ask for a reason and would bypass the audit service.

## D6. App role `admin` is separate from Django superuser (2026-12-05, PO approved)

- **Decision:** the role field (`viewer`/`member`/`admin`) controls app permissions. Superuser controls Django admin access and the hard-delete command. `createsuperuser` also gives the role `admin`.

## D7. System actor for commands (2026-12-05, PO approved)

- **Decision:** `AuditEvent.actor` may be empty, meaning "system". The action code names the command. Commands accept an optional `--actor <email>`.

## D8. Imported seed data keeps its original author text (2026-12-05, PO approved; Milestone 4)

- **Decision:** log author FK may be empty; `author_label` keeps the seed's text ("Claude (from chat)"). Imported ticks have no person and are stamped 12:00 local time on their date.

## D9. Audit stores the connecting IP only (2026-12-05, PO approved)

- **Decision:** `REMOTE_ADDR`; proxy headers are not trusted until the server setup is decided (Milestone 7).

## D10. Images: up to 6 per log entry, re-encoded as JPEG quality 80 (2026-12-05, PO approved; Milestone 5)

- **Why:** the spec says 6 (the prototype's 3 was a localStorage limit). JPEG because the paper will likely be LaTeX, which cannot include WebP.

## D11. Self-hosted fonts (2026-12-05, PO approved)

- **Decision:** Inter and Inter Tight woff2 files (SIL OFL) under `static/fonts/`, no Google Fonts request. Until the files are present, browsers fall back to the system font (the prototype's own fallback stack).
- **Why:** a private site should not make third-party requests on every page view.

## D12. Dependencies and permissions to confirm later (2026-12-05, PO approved)

- Ask before adding: Pillow (Milestone 5), a markdown library plus `nh3` sanitizer (Milestone 4), whitenoise (Milestone 7).
- Soft delete (always with reason): log entries by their author or an admin; inventory and extra progress items by any member. All roles, viewers included, can read Activity.

## D13. Runtime data under `var/` (2026-12-05)

- **Decision:** the SQLite database, uploaded media and collected static files live under `var/` (ignored by git); `DATABASE_URL` overrides the database.
- **Why:** one directory to back up or move; nothing machine-specific in the repo.

## D14. The prototype stylesheet is reused unchanged (2026-12-05)

- **Decision:** `static/css/hub.css` is the prototype's CSS extracted verbatim; web-app additions go in `static/css/site.css`.
- **Why:** keeps the prototype's look exactly and makes later diffs against the prototype trivial.
- **Rejected:** rewriting the CSS per page (drift from the prototype).

## D15. Test settings module (2026-12-05)

- **Decision:** pytest uses `config/test_settings.py`, which sets a test-only `SECRET_KEY` and `DEBUG=False` before loading the normal settings.
- **Why:** the real settings refuse to start without `SECRET_KEY`; tests must run without a `.env` (e.g. on a CI machine).

## D16. Approval gate: a login backend plus a login stage (2026-12-05, Milestone 2)

- **Decision:** `accounts.backends.ApprovedUserBackend` (allauth's backend) refuses users without `approved_at`. Django re-checks this on every request, so pending or deactivated users have no working session anywhere (allauth, Django admin, old cookies). A custom allauth login stage, `accounts.stages.ApprovalStage`, runs **after** email verification and shows "awaiting approval" without signing the user in. No auto-login after email confirmation or password reset.
- **Why:** allauth's `pre_login` hook runs before the email-verification stage; gating there would stop verification emails from ever being sent. A single hook is also not enough (security review).
- **Rejected:** checking approval only in `pre_login` or only in views.

## D17. Audit append-only in Python; database privileges on the server (2026-12-05, PO decision)

- **Decision:** no database triggers. Append-only is enforced in `AuditEvent` (no second save, no delete) and its queryset (`update`, `delete`, `bulk_update`, `update_or_create` raise), and the admin is read-only. `actor` uses `PROTECT`, so users with history are never hard-deleted (deactivate instead). **Milestone 7:** on the server, the app's database user gets no UPDATE/DELETE privilege on the audit table.
- **Why:** PO choice; keeps migrations plain and portable. The database privilege on the server is the hard guarantee.
- **Rejected:** vendor-specific UPDATE/DELETE triggers (schema review suggestion).

## D18. Account rules enforced in the database and services (2026-12-05, Milestone 2 reviews)

- **Database:** email stored lowercase (CHECK) and unique; role in the list; `approved_by` only with `approved_at`; first/last name and department not blank; a superuser always has role `admin`.
- **Services:** only active, approved admins act; no admin may change their own role or deactivate themselves; at least one active admin remains; only a superuser can change a superuser's role or active state; actions check the current state (only pending users can be approved). A reason is required for role change, deactivation and reactivation, checked centrally in `audit.services.record()` (`REASON_REQUIRED`).
- **Snapshots:** an explicit field list (`accounts.services.SNAPSHOT_FIELDS`), never the password hash.

## D19. No email changes in Milestone 2 (2026-12-05, PO decision)

- **Decision:** allauth's email page answers 404 and `ACCOUNT_MAX_EMAIL_ADDRESSES = 1`. The email is the identity; changing it would need the @metu.edu.tr check again. Revisit if someone needs it.

## D20. Passwords, rate limits and cache (2026-12-05, PO decision for the length)

- **Decision:** minimum password length 10. allauth rate limits are set explicitly in settings. Django's database cache holds the counters (shared by all server processes; created with `createcachetable`). Sessions last 14 days.
- **Rejected:** Redis (a new service for 8 users). Trusting proxy IP headers for rate limits is decided in Milestone 7.

## D21. Google sign-in settings (2026-12-05, Milestone 2 security review)

- **Decision:** never sign in or connect accounts because emails match (`SOCIALACCOUNT_EMAIL_AUTHENTICATION*` off), always show the sign-up form so people confirm their names and pick a department, the email field there is fixed to Google's address, no OAuth tokens stored, scopes `profile` and `email` only.

## D22. Django admin behind allauth (2026-12-05, Milestone 2 security review)

- **Decision:** the admin's login view redirects to allauth's sign-in (same rate limits and approval check); the admin path comes from `ADMIN_URL` (default `admin/`). Only staff (superusers) get in; users and audit events are read-only there (D5).

## D23. createsuperuser: @metu.edu.tr only (2026-12-05, PO decision)

- **Decision:** the same address rule as password sign-up, enforced in `accounts.services.create_superuser` (so it also holds with `--noinput`); the prompt asks again for other addresses. The superuser is approved, role `admin`, its email counts as verified (typed in by whoever runs the server), and the creation is audited with the system as actor.

## D24. Department and subteam (2026-12-05, PO decision)

- **Decision:** `department` (required at sign-up, both ways) and `subteam` (optional, set only by admins on the Team page, audited as `user.subteam_change`, no reason needed). Both lists live in settings (`TEAM_DEPARTMENTS`, `TEAM_SUBTEAMS`) as (code, English label). The model reads them through a function, so extending a list needs no migration; the database only refuses an empty department. Department codes are the short names (`EEE`); people are credited as "Name · EEE · Avionics" (`User.credit`): department code and short subteam name from `TEAM_SUBTEAM_SHORT_NAMES` (PO decision, 2026-12-05), falling back to the label; the full subteam label appears on the person page and Team cards. `promote_admin` stays @metu.edu.tr only (PO confirmed).
- **Rejected:** a fixed list in a database CHECK (each new department would need a migration).

## D25. What the audit trail records for accounts (2026-12-05, Milestone 2)

- **Decision:** sign-up, superuser creation, approval, role change, subteam change, deactivation, reactivation. allauth's own sign-in bookkeeping is not audited: sign-ins, email confirmation, password change and reset, Google connections, `last_login`.
- **Why:** these are authentication events, not changes to team data; recording them would need signal handlers (SPEC 3 asks for service-layer calls) and would flood the Activity page.

## D26. Activity page (2026-12-05, Milestone 2)

- **Decision:** every approved role can read it (D12); filters by person, action and a local-time date range (converted to UTC bounds); 50 per page. IP addresses are shown only in the read-only Django admin. Links to a user target go to that person's page (superseded by D29; first version linked the admin-only Team page).

## D27. promote_admin command (2026-12-05, PO request)

- **Decision:** `python manage.py promote_admin <email> [--reason ...] [--actor <superuser email>]` makes an existing, active account a superuser admin: approves it if pending, sets role `admin`, staff and superuser, marks its email verified. It goes through `accounts.services.promote_to_superuser` and writes one audit event (`user.promote_superuser`, reason required; a default reason names the command), with the system as actor unless `--actor` names an active superuser (D7). Only @metu.edu.tr accounts, like `createsuperuser` (D23); the PO may relax this.
- **Why:** the first admin signed up through the web form; the server will need the same path.

## D28. Visual design follows the prototype (2026-12-05, PO request; superseded by D30)

- **Decision:** `static/css/hub.css` is the prototype's stylesheet unchanged (tokens, light/dark, `.top`, `.views`, `.card`, `.sb`, `.chip`, `.lf`, `.stack`); `static/css/site.css` adds only what the app needs beyond it. Inter and Inter Tight are served from `static/fonts/` (Fontsource woff2, OFL licence files beside them), never from a font CDN. allauth pages use our layout through overrides of its element templates (`templates/allauth/elements/`) and a few page templates with sentence-case copy. The Team page is one card per person; event tables (Activity, person page) stack into labelled blocks below 1000 px, so nothing scrolls sideways on a 390 px phone.
- **Why:** the team already knows the prototype's look; local fonts keep the app working offline and send no visitor data to a third party.
- **Rejected:** a CSS framework (needs a build or fights the prototype's tokens); restyling allauth with CSS only (its default markup puts errors above fields and uses colon labels).

## D29. Person page and readable changes (2026-12-05, PO request)

- **Decision:** `/people/<id>/` shows one person's credit, role and state, email, department, subteam, approval, and their history (changes by them and to them), to every approved role. IP addresses stay admin-only. Names in the header, Team and Activity link to it. Changes in event tables read in plain English: each app registers, next to its target describer, a change describer in `audit.targets` (field labels, choice labels, names instead of ids, local times); stored audit data is unchanged. (The event table became the timeline: D37.)
- **Why:** "approved_by_id: – → 1" means nothing to a reader of the paper's raw material; the audit rows stay exact, only their display changes.

## D30. Design system: a combination of the three directions (2026-12-05, PO decision)

- **Decision:** `docs/DESIGN.md` governs every page (CLAUDE.md rule 11):
  - From *Mission report*: the top bar with two countdowns and the phase bar.
  - From *Flight deck*: the collapsible rail and the "This week" cards.
  - From *Drawing set*: the title block.
  - Type: Archivo (wide display) and Atkinson Hyperlegible Next (text).
  - Brand: flight-director magenta. Status: teal, violet, red and grey, so that the Arcadia layer colours stay as they are.
  - Tokens live in `static/css/tokens.css`, generated by `docs/design/tokens.py`, which solves every colour to ≥ 4.5:1 in both modes. `hub.css` (the prototype's stylesheet) and Inter are removed.
  - The phone has a bottom tab bar (Architecture, Log, Tests, Inventory, More) and a floating New entry button.
- **Why:** the team wanted a site they enjoy using every day. The countdowns keep the competition in view on every page. Generating the tokens lets the base be switched (e.g. to Mission report) without touching pages.
- **Rejected:**
  - Keeping the prototype's look (D28): functional, but generic.
  - One direction as is: each had one strong idea the others lacked.
  - Green and amber for status: they would collide with SA green and PA yellow.

## D31. Light/dark preference on the account, not audited (2026-12-05, PO decision)

- **Decision:** `User.theme` (`system` | `light` | `dark`, default `system`) is set from the account menu (`POST /accounts/theme/`, any approved user, for their own account only). The server renders it as `data-theme` on `<html>`. Changing it writes **no** audit event: the one deliberate exception to CLAUDE.md rule 3. The rail's collapsed state is kept in the browser's `localStorage`.
- **Why:** it is a personal display preference that changes nothing anyone else sees. Auditing it would fill Activity and person pages with noise. Storing it on the account makes it follow the person to every device, with no flash of the wrong theme.
- **Rejected:** an audited preference (noise); `localStorage` only (does not follow the person).

## D32. Calendar as data, seeded by a data migration (2026-12-05, PO decision; the test fixture part superseded by D38)

- **Decision:** the `deadlines` app holds `Deadline`:
  - Fields: name, kind official/team, start date, optional end date, status estimated/official, note, order.
  - Soft delete with reason. Admin-only changes through `deadlines/services.py`, audited as `deadline.create`, `deadline.update` (changed fields only) and `deadline.delete` (reason required).
  - Migration `0002_seed_2027_calendar` inserts the 2026 official calendar shifted by one year, all Estimated, each with a `deadline.create` event with no actor ("System").
  - Countdown rules are in `deadlines/timeline.py` and DESIGN.md §6. The competition is the last competition stage, so no extra field is needed.
  - ~~Tests start with an empty audit trail: an autouse fixture in `conftest.py` deletes the seeded events inside each test's transaction.~~ Superseded by D38: the append-only rule holds in tests too.
- **Why:** every install, including the later server, starts with the same calendar, and admins keep it current without code changes.
- **Rejected:** a management command (one more manual setup step); hard-coded dates.

## D33. Global search and the Turkish fold (2026-12-05, PO decision)

- **Decision:**
  - `core/text.fold()` maps İ/I/ı → i, then ç ğ ö ş ü → c g o s u, strips other accents, case-folds and collapses spaces.
  - `User.search_text` stores the folded name, email, department (code and name) and subteam (name and short name). It is refreshed on every save, including saves with `update_fields`. Migration `accounts.0003` fills it for existing accounts; it adds derived data only, so it is not audited.
  - `core/search.py` returns groups of results; every word of the query must match.
  - The Search page (`/search/`) is behind the top-bar box and the `/` key. Each milestone adds its group.
- **Why:** CLAUDE.md rule 6 (folded column, one utility) and the UX rule of one search for everything.
- **Rejected:** folding in the query with database functions (not portable between SQLite and PostgreSQL).

## D34. The Team roster is readable by everyone (2026-12-05, PO decision)

- **Decision:** `/team/` is open to every approved role and shows active people with subteam, department and role. Pending and deactivated accounts and the management controls stay admin-only. All Team write views still require admin, tested per role.
- **Why:** the phone's More menu lists Team for everyone, and knowing who is in which subteam is everyday information.
- **Rejected:** keeping it admin-only (members would have no list of the team).


## D35. Local time is Northern Cyprus (2026-12-05, PO decision)

- **Decision:**
  - `TIME_ZONE = "Asia/Famagusta"`: UTC+2 in winter, UTC+3 in summer. Storage stays UTC. Every displayed time, "Today", the countdowns and Activity's date-filter day boundaries use it. The copy says "local time (Cyprus)".
  - `core/dates.py` formats times for people: "5 Dec, 20:33" in lists, "Saturday 5 December 2026, 20:33 (UTC+2)" in full. No ISO strings and no monospace in the UI.
  - `Deadline.time` (optional) is Turkish time for competition stages (`deadlines.models.COMPETITION_TIME_ZONE = "Europe/Istanbul"`, as TEKNOFEST publishes it) and local time for team milestones. When the two clocks differ (Cyprus winter), both are shown: "23:59 Turkish time (22:59 Cyprus time)", with the local date when it falls on another day.
- **Why:** the team is at METU NCC. Istanbul has no daylight saving and is UTC+3 all year, so in winter it was an hour off.
- **Rejected:** keeping Europe/Istanbul (wrong half the year); converting official times to local time when stored (the organisers' published time would be lost).

## D36. Minimal style and the collapsed phase bar (2026-12-05, PO decision)

- **Decision:**
  - Fewer borders and more space. Rounder shapes from tokens: controls 12 px (`--radius`), cards 16 px (`--radius-lg`), small marks 6 px (`--radius-sm`), chips fully round (`--radius-pill`).
  - Brand magenta only for the one primary action and for active states (current rail item, current tab, today marker, focus ring). Links are ink. "New entry" is a plain button with a magenta plus; on the phone a raised floating button.
  - The phase bar is one thin line: done part solid, the rest muted, a "today" marker, dots evenly spaced (a diamond for team milestones), and a single label, "Next: <name> · <days>". A dot shows a tooltip on hover, focus or tap (name, dates and time, Estimated or Official, days left or ago). A chevron opens the full list with a link to the Calendar; the choice is remembered in the browser like the rail. The header is about 100 px tall instead of 170.
- **Why:** one focal point per screen; the phase bar's full list was useful once a day, not on every page view.
- **Rejected:** dots placed by date (stages a week apart overlap on a phone); hiding the phase bar entirely (the countdowns alone do not show the sequence).

## D37. Activity as a day-grouped timeline (2026-12-05, PO decision)

- **Decision:**
  - The timeline component (`audit/timeline.py`, `audit/_timeline.html`) groups events by local day ("Today", "Yesterday", weekday, then date). Each day has a full-width header (heading, full date muted on the same line, and a dimension line with the day's count, as in the Drawing set), and the events use the full width under it. Each item is one sentence: the actor's subteam dot and name, what they did and to whom ("Tunay Arıcı approved Can Yıldız as Member · Software"), a neutral tag, the time, and the reason as a muted line.
  - Consecutive events by the same person on the same target within 2 minutes are merged into one item. The item keeps every record, and the open view lists them one by one, so nothing in the trail is hidden.
  - Each app registers a phrase describer next to its target and change describers (`audit.targets.register_phrases`).
  - Items open in place with native `<details>` (mouse, Enter or Space; no script). `/activity/<id>/` renders the page that holds the event with it open and focused.
  - The IP address is shown to admins in the open view (it was admin-only in the Django admin before).
  - Filters apply themselves (`site.js` fetches the filtered page and swaps the list; without script an Apply button shows). On a phone they fold behind a "Filters" button.
  - The person page uses the same component, and so will the Project log.
- **Why:** a table of six columns read like a database dump; a sentence per change reads like the team's history.
- **Rejected:** a separate event detail page (loses the context of the day); merging by action type only (would hide who did what).

## D38. Tests never empty the audit trail (2026-12-05, PO decision; supersedes the fixture in D32)

- **Decision:** the autouse fixture that deleted audit events and the `keep_seed_audit` marker are removed. Tests assert the delta: the `new_events` fixture returns the events written after it was set up, so a test checks that its action added exactly the expected events. Tests that need an event at a known time still place it with `QuerySet.update` on that one event.
- **Why:** the append-only rule holds in tests too. A test that only passes on an empty trail would hide a bug where an action writes stray events.

## D39. Performance budget (2026-12-05, PO decision)

- **Decision:** DESIGN.md §10, checked by `core/tests/test_budget.py` on every test run:
  - No JS framework: one small `site.js`. CSS + JS under 100 KB gzipped (about 11 KB now).
  - At most two font families, latin and latin-ext subsets only. The variable fonts are cut to the axis ranges the CSS uses (Archivo weight 600–800 and width 88–125 %; Atkinson weight 400–700) by `docs/design/fonts.py`: 229 KB → 147 KB for all four files. The latin files are preloaded, `font-display: swap`. Atkinson's latin-ext file is preloaded too (12 KB, 2026-12-06): Turkish names sit in body text on almost every page, and on a slow phone network its late swap moved text (a CLS of 0.0001 in a Slow 4G trace). Archivo's latin-ext file (55 KB) stays lazy; it caused no shift.
  - No layout shift: each family has an Arial fallback with matched size and line metrics (`size-adjust` and the overrides, generated into `tokens.css`), and the boxes that sized themselves to text (logo, countdowns, "Next" label, title block) have fixed widths. Measured in headless Edge with a cold cache: CLS 0 in most loads, at most 0.003 (good is under 0.1).
  - Pages work before any script runs: tooltips on hover and focus, events open with `<details>`, filters have an Apply button.
  - Motion only on transform and opacity, 120–180 ms. The rail now collapses without a width animation, and the landing mark fades in with opacity.
- **Why:** the site is used on phones in the hangar and on the competition field, often on weak connections.
- **Rejected:** dropping Archivo for a system font (loses the countdowns' voice); a font loading API script (more code than `font-display` plus fallback metrics).

## D40. No search indexing; a favicon generated from the tokens (2026-12-06, PO decision)

- **Decision:**
  - Every page carries `<meta name="robots" content="noindex, nofollow">`, and `/robots.txt` (served without signing in) disallows everything.
  - The favicon `static/img/favicon.svg` is the logo mark in the `--brand` colour, light or dark with the browser's scheme. `docs/design/tokens.py` writes it in the same run as `tokens.css`, reading the mark's path from `templates/_icons.html`.
- **Why:**
  - The hub is private team data behind a sign-in. A search result for it is useless at best and leaks its existence at worst.
  - Lighthouse flagged the missing favicon (a 404 on every page).
  - A hand-made icon file would hard-code the brand colour, but a palette change must stay a tokens-only change (PO, 2026-12-06).
- **Rejected:**
  - A meta description: it serves search engines, and this app should not be in them.
  - A hand-drawn favicon, or a PNG/ICO set: these hard-code the colour and need an image tool.

Note: a crawler that obeys robots.txt never fetches a page, so it never sees that page's noindex. Both are kept, as asked: robots.txt stops fetching, and the meta tag covers any page reached another way.

## D41. Members set the owners of model nodes and interfaces (2026-12-06, PO decision; changes SPEC §2 and §4)

- **Decision:**
  - The architecture model stays admin-edited (SPEC §4).
  - Its ownership fields are the exception: a node's or interface's owner subteam and owner person are set by members and admins, audited.
  - Node progress is computed from linked rail items and test results, never entered (SPEC §4.1).
- **Why:**
  - Owners change as work is handed over, and the people doing the work know first; waiting for an admin would let the diagram go stale.
  - Ownership changes no engineering content.
- **Rejected:**
  - Admin-only ownership: a bottleneck on one person.
  - Ownership per person only: the team works by subteam, and people inherit their subteam's nodes.

## D42. Rule outcome categories show their Turkish term (2026-12-06, PO decision; an exception to CLAUDE.md rule 1)

- **Decision:**
  - Outcome categories are stored as English codes (`eliminated`, `cannot_fly`, …) with English labels.
  - The UI shows a Turkish term beside each label, e.g. "Cannot fly (UÇAMAZ)". *(Corrected 2026-12-28: the list of terms is our own, from the rules skill. V7 has no such list; it writes sentences such as "yarışmadan elenir" and "uçuş yapamaz".)*
  - Rule text in Turkish is data, as user-written text already is.
- **Why:** the team and the judges speak of the rules in Turkish, and a member must match a banner to the rulebook at a glance.
- **Rejected:**
  - English only: it loses the match to the source.
  - Turkish only: it breaks the English UI rule.

## D43. Violation alerts on every page, and they cannot be dismissed (2026-12-06, PO decision; refines SPEC §13; refined by D70 and D72)

- **Decision:**
  - A failed rule check shows a banner on every page and a status light in the top bar until the data no longer violates the rule.
  - Raising and clearing are audited events.
  - Rules, their check parameters and score coefficients are data, versioned per rulebook. The check types themselves are a small set in code.
- **Why:** an elimination found at technical inspection costs the season; the alert must be impossible to miss and impossible to silence while it is still true.
- **Scope:** in-app only. "Notifications" in SPEC §13 now means email or push, which stays out of scope.
- **Rejected:**
  - Dismissible alerts: they get dismissed.
  - Checks written as free code per rule: each rulebook year would need a developer.
  - A rules engine dependency: too much for about a dozen check types.

## D44. Inventory unit status becomes location/status; the mass budget counts "on aircraft" only (2026-12-06, PO decision; changes SPEC §8 and §4)

- **Decision:**
  - Unit status codes are `on_aircraft`, `ground`, `spare`, `ordered`, `faulty`, `retired`. They replace `stock`, `installed`, `ordered`, `faulty`, `retired`.
  - Part types gain "in use" (with a note when not).
  - The mass budget, the TPM current mass and the take-off mass rule count only `on_aircraft` units. A component list groups the in-use parts into On aircraft and Ground equipment.
- **Why:**
  - "Installed" was ambiguous for ground equipment (RC transmitter, GCS laptop), which is used but must never count toward take-off mass.
  - The rules check (D43) needs an exact on-aircraft set.
- **Migration:** the inventory is not built yet (Milestone 5), so no stored data changes. `import_seed` maps the prototype's values: installed → on_aircraft, stock → spare.
- **Rejected:** a separate "ground" flag beside the old status. Two fields could contradict each other, e.g. installed and ground at once.

## D45. Analysis files up to 200 MB (2026-12-06, PO decision; changes SPEC §9)

- **Decision:**
  - Input and output files of analyses and simulations may be up to 200 MB each. Images stay at 15 MB, re-encoded.
  - Longer videos are external links (unlisted YouTube or Drive).
  - The GitHub mirror gets only text, CSV and small images from analyses; large files are listed by name, size and sha256.
- **Why:**
  - CFD and FEM inputs and results (meshes, OpenFOAM cases) are far larger than photos, and they are the evidence behind the paper's conclusions.
  - Git is the wrong store for them.
- **Consequences for the server (Milestone 7):** the request size limit and the upload timeouts must allow 200 MB; uploads stream to disk rather than memory; the disk and the backup must have room.
- **Rejected:**
  - Raising the image limit for everything.
  - Committing large files to the mirror.
  - Git LFS for the mirror: an extra service and its storage, for a copy that is only read.

## D46. A Dracula theme as an optional fourth choice (2026-12-06, PO decision; extends D31; later)

- **Decision:**
  - The theme choice becomes Device / Light / Dark / Dracula. Device stays the default.
  - Dracula uses the MIT-licensed Dracula palette as a dark variant generated by `docs/design/tokens.py`. Its hues are mapped onto our meaning families so that no two families share a hue, with every text colour at 4.5:1 and every control edge at 3:1 (the script refuses less).
  - Not built now; DESIGN.md gains it when it is.
- **Why:** the product owner wants it as an option beside our own dark theme. Generating it from the same script keeps every page on tokens and keeps the contrast checks.
- **Rejected:** a hand-written override stylesheet. It would bypass the token checks and drift from the meaning families.

## D47. Rule checks and the score read only typed measurements (2026-12-06, PO decision; adds to SPEC §6)

- **Decision:**
  - A registry of measurement types (code, English label, unit), admin-edited and audited. The first set: `setup_time` s, `failsafe_reaction` s, `lap_time` s, `drop_error_2x2` m, `drop_error_4x4` m, `takeoff_mass` g.
  - Test and flight log entries pick a type from the list and give a value; the unit comes from the type.
  - Rule checks and the score compute only with these.
  - Free key/value/unit rows may be added for information; nothing reads them.
- **Why:** a check that parses free text ("setup ~7,5 dk") would silently miss or misread values, so a violation alert could stay silent. Fixed codes and units make every check exact.
- **Rejected:**
  - Free key/value rows for everything: misspelt keys and mixed units.
  - One fixed column per measurement on the log entry: every new measurement type would need a migration.

## D48. The technical-inspection date is a team calendar date (2026-12-06, PO decision; adds to SPEC §10a)

- **Decision:**
  - The check "motor, ESC or propeller changed after technical inspection" compares against a team calendar date marked "technical inspection", entered by an admin. At most one live date carries the mark.
  - Part changes come from the inventory's audit trail.
  - Without a date, the check shows "not checked".
- **Why:** each team is inspected on its own day; the official calendar only gives the inspection period.
- **Rejected:** an official calendar date, which is the period and not our day.

## D49. Score presets start as assumptions (2026-12-06, PO decision)

- **Decision:** every score preset and generator bound starts with status `assumption`, with its visible badge. No calibrated past results are known; finding published results is part of Milestone 3c.
- **Why:** an estimate must not look like data.

## D50. The official rulebook is in the repository, and it is the only authority (2026-12-06, corrected 2026-12-28, PO decision)

- **Decision:** `docs/rules/2026/` holds three PDFs (about 22 MB), committed. Only the first is an authority; where the others, the rules skill or the spec differ from it, it wins.
  - `2026_IHA_Yarismalari_Sartnamesi_TR_V7.pdf`: **the official rulebook**, version V7 (6 September 2026), 84 pages, Turkish, searchable text. Page numbers everywhere in this project are the ones **printed** at the foot of its pages; the PDF viewer's number is one higher.
  - `IHA_sartname_kriterleri_v2.pdf`: an **image-only excerpt**, 16 long pages of screenshots. It shows selected pages of V7, then the organisers' report guide (PSR Hazırlama Kılavuzu), their video guide (Video Hazırlama Kılavuzu) and one page of the THK pilot-training guide. It is the only copy of those guides here, and they are not the rulebook.
  - `IHA_Sabit_Kanat_Kurallar_ve_Puanlama_Ozeti_2026.pdf`: **the team's own summary** (30 November 2026), 13 pages. Not official.
  - `2026_IHA_Yarismalari_Sartnamesi_TR_V7.txt`: the text of V7, made from the PDF, for the test that checks every quote. The PDF decides.
- **Corrected 2026-12-28:** this entry used to say that the folder held "the two official PDFs". It held the summary and the excerpt; the full rulebook was added on 28 December.
- **Why:**
  - They are public documents.
  - The repository is private.
  - The spec and the rules data cite their pages, so the source must travel with the code.
- **Rejected:** keeping them local only, which leaves citations nobody else can check.

## D51. The model file is imported by upsert and retire (2026-12-06, Milestone 3)

- **Decision:**
  - `import_model` matches every row by its key in `data/model.json` and updates it in place. A row that left the file gets `retired_at`; one that comes back is un-retired. Nothing imported is ever deleted, so owners, ticks and audit targets keep pointing at real rows.
  - The whole file is checked before anything is written (unknown references, allocations that skip a layer, flows across layers, duplicate keys); one transaction, all or nothing.
  - One audit event per import that changed something (`model.import`), with the counts and changed keys; an unchanged file writes nothing.
  - Owners are kept, except on an element that is retired or moves to OA or SA, or an interface that is retired or leaves PA: its owner is cleared, and the import lists it.
  - Join rows (requirement ↔ function, capability ↔ element) are replaced, not retired: they carry no state of their own.
- **Why:** the file stays the source of the model (SPEC §4), while the team's own data (owners, ticks) lives only in the database and must survive every re-import.
- **Rejected:** delete and re-create, which breaks every foreign key and the audit trail; editing the model in the admin (SPEC §4 C, still "Could").

## D52. On a phone the diagram is an overview; the element list is the interactive view (2026-12-06, PO decision)

- **Decision:** at 760 px and below the diagram is drawn fit-to-width as a picture, hidden from assistive technology and with no targets. The element list below it, present at every width, selects elements.
- **Why:** the 1000-unit canvas at 390 px gives boxes of 10 to 15 px, far under the 44 px target rule (DESIGN.md §7), and panning would break the rule against sideways scrolling.
- **Rejected:** a pannable, zoomable diagram on the phone.

## D53. Seeded ticks have no person (2026-12-06, Milestone 3)

- **Decision:** the 13 ticks from `data/seed_state.json` carry the date the prototype recorded (12:00 local time) and no person. The rail shows them as "imported", and each writes a `progress.tick` event by the system with `source: "seed"`.
- **Why:** the prototype stored only a date per tick; inventing a person would put a false name into the record the paper is written from.
- **Rejected:** attributing them to the admin who ran the import; a separate "checked source" column, since a missing person only ever comes from the seed (people are never hard-deleted).

## D54. Capabilities link to SA functions and LA components (2026-12-06, PO decision)

- **Decision:**
  - The capability map in `docs/plans/capability-map.md` is in `data/model.json`: each `caps` entry lists the node keys it exercises. The draft was approved with F2 and ekf added to autonomous take-off and landing.
  - A capability links only SA functions and LA components. `import_model` refuses an OA or PA key.
  - F1 (lift and thrust) is linked to take-off only.
  - Each linked capability adds one to an element's progress total, and counts as done when its latest test result is a success (SPEC §4.1). Until test results exist (Milestone 4), a linked element with every step ticked stays "in progress".
- **Why:** an element is done when its steps are done and the flights that use it have passed. PA hardware is covered by its rail steps and, from Milestone 5, by inventory; counting flight tests toward a part would mark it done for work other parts did.
- **Rejected:** linking PA parts (e.g. `fs` → flight controller and receiver); linking F1 to every flight capability.

## D55. A failed form shows its error inside the form (2026-12-07, Milestone 4)

- **Decision:** the view flashes the error for a named form (`flash_form_error(request, "untick-12", errors)`) and redirects to that form's anchor. The page shows the error inside the form, marks the field `aria-invalid` with `aria-describedby`, opens the disclosure that holds it, and `site.js` focuses the field. Form keys come only from the server (`^[a-z0-9.-]{1,40}$`). Messages are kept in the session, not a cookie.
- **Why:** after a redirect the page landed on the form while the message sat in the banner at the top, out of view (Milestone 3 QA, WCAG 3.3.1). Forms with their own page (the log form, the calendar's add and edit) still re-render with status 400 and keep what was typed.
- **Alternatives rejected:** putting the error in the redirect's query string (reflects user-controlled text in the URL); re-rendering instead of redirecting on every list form (loses the page's scroll state and breaks the back button).


## D56. Markdown in log entries: markdown-it-py and nh3 (2026-12-07, PO approved; Milestone 4)

- **Decision:** the text of an entry is stored as typed (Markdown source) and rendered on display by markdown-it-py in CommonMark mode with raw HTML, images and bare-domain links off, then cleaned by nh3 with a short tag list. Links keep only `href` (http, https, mailto) with `rel="noopener noreferrer nofollow"`; relative links are refused. Headings shift down three levels. Pinned: markdown-it-py 4.3.0 (with mdurl 0.1.2) and nh3 0.3.8.
- **Why:** CommonMark is what GitHub shows, and the Milestone 6 export writes these texts to GitHub as `.md`. Two guards, because stored XSS is the main risk of rendering user text. No `<img>`: pictures come through the image pipeline (Milestone 5), never as a request to another site.
- **Alternatives rejected:** Python-Markdown (not CommonMark); rendering and storing HTML (a sanitiser bug would then live in the database).

## D57. What a log entry carries (2026-12-07, PO approved; Milestone 4)

- **Decision:** an entry has its own `subteam`, pre-filled from the author and changeable, so it keeps its subteam when a person changes team later. A flight is a **test** entry with a Flight checkbox; capability results, measurements and Flight exist only on test entries (the service refuses them on other types, and changing a test to another type removes them and says so in the audit event). The type, language and subteam are language-neutral codes.
- **Why:** DESIGN §7.1 pre-fills the subteam, and the cards and timeline colour by it. The score and the rule checks (§10b, §10c) read flight tests; a sixth type would split "tests" in two.
- **Alternatives rejected:** a sixth type `flight`; results on any type, as in the prototype.

## D58. Children of an entry are owned parts, updated in place (2026-12-07, Milestone 4; schema review)

- **Decision:** capability results, measurements and other values belong to their entry. The service updates them in place (results by capability, measurements and other values by position) and removes only the surplus rows; nothing else deletes them. Their history is the `log.edit` event, which holds the before and after lists. Only the entry itself is soft-deleted.
- **Why:** replacing the rows on every save would churn their keys (a later gallery or export points at them) and conflicts with PROTECT on every foreign key. An unchanged save writes nothing.

## D59. The latest result of a capability (2026-12-07, Milestone 4; schema review)

- **Decision:** the latest result is the one on the latest live entry by entry date, then by creation order. A back-dated entry therefore does not displace a newer one, and changing an entry's date moves its result. The streak counts successes backwards in the same order, and a partial or a failure ends it; the success rate counts partials as attempts, not successes (the prototype's rules).

## D60. Issues this week; who sets "verified" (2026-12-07, PO decision; Milestone 4)

- **Decision:** the fifth "This week" card is **Issues this week** (lit when more than 0), because decisions have no open or closed state. The team's rule "N successes in a row = verified" (default 3, range 1 to 20) is set by admins on the Test analysis page, with a reason, audited (`analysis.rule_change`). Measurement types are added, edited and retired (and restored) by admins, audited; a type's code never changes.

## D61. A test entry needs at least one result (2026-12-08, PO decision; Milestone 4)

- **Decision:** `create_entry` and `update_entry` raise a `ValidationError` for a test entry with no capability result (rule 10: the rule lives in `services.py`, so it holds without HTTP). The form shows the service's message. A capability named by a link (`?capability=fs`) is listed and marked but starts unset, so every result is an explicit choice. The seed importer keeps a historic test entry without results as it is and logs a warning.
- **Why:** a test entry with no result says nothing to the analysis, and a pre-selected "Success" would let a result be recorded without anyone choosing it.
- **Alternatives rejected:** checking only in the form (the rule would not hold for other callers); failing the seed (it would block importing the team's history).

## D62. Photos are re-encoded WebP, stored privately (2026-12-08, PO decision; Milestone 5)

- **Decision:** Pillow moves from the development requirements to the runtime ones.
  - **The pipeline (`core/images.py`):**
    - an upload is at most 15 MB, and a request at most 6 files and 40 MB;
    - only the JPEG, PNG and WebP decoders are used;
    - at most 25 million pixels, checked before decoding;
    - still photos only.
  - **The output:** the camera rotation and the colour profile are applied, then the pixels go into a new image. The result is WebP at quality 80, longest side 1600 px, plus a 400 px thumbnail.
  - **Not kept:** no EXIF, GPS, XMP, ICC or text chunk, and never the original.
  - **Storage:** files go under `MEDIA_ROOT`, by default `var/media`, with random names. They are served only through a view that checks the role.
- **Why:**
  - Rule 7 and SPEC §9.
  - WebP is about 30 % smaller than JPEG at the same look and keeps transparency.
  - The limits keep one request to a bounded amount of memory and CPU.
- **Alternatives rejected:**
  - JPEG output.
  - Storing the original.
  - `ImageField`: it reopens the file with Pillow on every validation.
  - HEIC support (`pillow-heif`): iOS sends JPEG from a web form.

## D63. Datasheet PDFs are stored as uploaded and only downloaded (2026-12-27, PO decision; Milestone 5; changes Q5 of the plan)

- **Decision:** a part type has up to 5 uploaded PDFs (`PartDocument`) beside its datasheet link.
  - **Upload:** members and admins. At most 20 MB. The type comes from the content (`%PDF-` at the first byte), never from the name or the browser's content type.
  - **Source:** each document says whether it is `official` (the manufacturer's) or `compiled` (put together by the team).
  - **Storage:** the bytes are kept as they are, under `MEDIA_ROOT` with a random name. The uploader's file name is sanitised and used only as the download name.
  - **Download:** approved viewers and up, by id, always `Content-Disposition: attachment` as `application/pdf` with `nosniff`. Never inline, never a public URL.
  - **"To verify: datasheet"** clears with a link or a live document.
  - The files are never committed to git and never exported to the GitHub mirror.
- **Why:**
  - Manufacturers' pages move or disappear, and some parts have no page at all; the paper needs the document that was used.
  - A PDF can carry scripts and cannot be cleaned without a new dependency. As a download it opens in the reader's own program, not in this site's origin.
  - The documents belong to third parties, so they are not republished in the mirror.
- **Alternatives rejected:**
  - Showing the PDF in the page.
  - Re-writing PDFs with a library: a new dependency, and the file would no longer be the manufacturer's.
  - Links only.

## D64. The seed's inventory is the checked parts; datasheet weights are not masses (2026-12-27, PO decision; Milestone 5)

- **Decision:** `data/seed_state.json` was edited in place from a check of the real parts (8 part types, 10 units). `mass` stays empty for all of them. The manufacturer's or retailer's weight is a spec line, "Datasheet weight: …".
- **Why:**
  - The inventory had never been imported, so no database needs a correction.
  - The mass budget is compared with the 4 kg elimination limit, so it adds only weighed values. A datasheet weight can leave out cables or a carrier board.
- **Alternatives rejected:** filling `mass` from the datasheets and marking it as unweighed: a second kind of mass in every sum.

## D65. The inventory seed skips a part that is already there under its name (2026-12-28; Milestone 5)

- **Decision:** `import_seed` creates a part and its units only when no part has its `seed_key` (deleted parts included) and no live part has its name and revision. The second case prints a warning and the rest of the seed is imported.
- **Why:** the team may add a real part by hand before the seed is run. That must not block the ticks and the log, and must not make a second row.
- **Alternatives rejected:** aborting the whole seed; merging the seed's units into the hand-made part (it would guess which physical pieces are the same).

## D66. A log entry's photos are saved with the entry, all or nothing (2026-12-28; Milestone 5)

- **Decision:** the New and Edit entry forms take the photos. A refused photo, or more than 6, saves nothing: the form comes back with the typed text and asks for the photos again. A new *part* is different: it is saved, and the photo error shows on its page.
- **Why:** an entry is often written in one go after a test. Saving it without the photos it describes is easy to miss; choosing the files again is quick.
- **Alternatives rejected:** saving the entry and reporting the photos afterwards; a separate upload step for every entry.

## D67. The take-off mass measure is found by its name (2026-12-28; Milestone 5)

- **Decision:** the architecture page shows the inventory's mass on the technical performance measure whose key is "Take-off mass (loaded)". A test fails if `data/model.json` renames it.
- **Why:** it is the only measure the inventory knows. A column for it would need a model change and an import rule for one row.
- **Alternatives rejected:** a `source` field on `Tpm`.

## D68. A part that is not in use does not count as "To verify"; a revision reads "Rev B" (2026-12-28, PO decision)

- **Decision:**
  - The "To verify" count, filter and card badge are about parts in use. A part that is not in use shows what is missing on its own page only.
  - An own design's revision is stored as typed ("B") and shown as "Rev B". Audit events, the CSV's Revision column and the edit form keep the stored value. A search for "rev" also finds any part with a revision, because the stored search text has only "B".
- **Why:** nobody will weigh a part that is no longer used, and "Centre wing segment B" reads as part of the name.
- **Alternatives rejected:** storing "Rev B" (changes stored data and past records).

## D69. How the 2026 rules are read (2026-12-28, PO decision; Milestone 3b)

- **Decision:**
  - Every rule quotes V7 and takes the outcome its own page states. No stated consequence means `mandatory`.
  - Two rules go further, by the general clause on p. 61 ("Şartnameye uymayan hava aracıyla yarışmaya katılan … elenir"): mass over 4 kg and a second camera are `eliminated`, marked "inferred".
  - Rules found only in the report or video guide are listed apart, without a status.
  - A partial capability result counts as at risk. Confirming a conduct rule means "the team has been briefed".
  - The limit applies to the heaviest payload set. Loaded (`takeoff_mass`) and unloaded (`takeoff_mass_unloaded`) are two measurement types; the member says which by choosing the type. Mass is compliant only with every part weighed, both payloads on and a loaded weighing logged.
  - Until the organisers answer, the stricter reading holds (`docs/rules/2026/questions-to-organisers.md`).
- **Why:** V7 is the only authority (D50), and our own sources differed from it in 20 places (`docs/plans/milestone-3b.md`).
- **Alternatives rejected:** `cannot_fly` for mass, which V7 does not say; trusting the parts list alone, which can lack a part.

## D70. Only elimination and cannot-fly rules raise the banner (2026-12-28, PO decision; refines D43)

- **Decision:** a failed check raises the banner on every page only when its outcome is `eliminated` or `cannot_fly`. All other failed checks show in the status light and on the Rules page. They are audited and cannot be dismissed either.
- **Why:** a slow practice setup in January would keep a red banner up for weeks, and the team would stop reading it.
- **Alternatives rejected:** the banner for every outcome (D43 as first written).

## D71. The second alert colour is the violet of "Partial" (2026-12-28, PO decision; changes SPEC §10b)

- **Decision:** what SPEC called amber uses the existing violet. No new token.
- **Why:** amber text on light lies ΔE 0.05 from the OA and PA layer colours; DESIGN.md allows no less than 0.080.
- **Alternatives rejected:** an amber token used only as a filled band.

## D72. An alert closes only when the rule is shown to be met (2026-12-28, PO decision; refines D43)

- **Decision:**
  - When a check goes from "at risk" to "not checked", its alert stays open as "Not confirmed fixed". It closes when the check is compliant, or when another rulebook version is activated.
  - An admin may correct a rule of the active version with a reason. That withdraws the rule's confirmation. Removing a rule or a check needs a new version.
  - The log refuses dates in the future: such an entry would stay "the latest" for months.
- **Why:** otherwise deleting an entry or emptying a mass would hide a real violation.
- **Alternatives rejected:** closing the alert as "not checked"; a new version for every correction, which would throw away all confirmations.

## D73. An admin can close an alert as "Record corrected" (2026-12-29, PO decision; refines D43 and D72)

- **Decision:**
  - An alert is never closed automatically because the old state is back. An admin can close it as "Record corrected", with a required reason, audited under their name.
  - Only when the current data meets the rule and nothing but history keeps the alert open: a different part fitted and taken off again (`changed_back`), the inspection moved (`date_moved`), a part filed under another category (`refiled`).
  - Never while the check is at risk, could not run, or lacks data. The service looks at the data anew when the admin confirms.
  - The form says: "Only if the aircraft itself never broke this rule."
- **Why:** a motor that was really swapped, flown and swapped back looks the same in the data as a corrected typing mistake, and it is an elimination (V7 p. 27). Only a person can tell them apart. A sensor filed as Camera by mistake must be fixable without taking it off the aircraft.
- **Consequence:** closing the alert does not make the check compliant. After `changed_back` it stays "not checked", because the app still cannot show that nothing changed.
- **Alternatives rejected:** closing the alert once exactly the inspected units are back on.

## D74. The time of the inspection date is when it was passed (2026-12-29, PO decision; refines D48)

- **Decision:**
  - The existing time field of the marked date is the time the inspection was passed, in the team's local time. A change recorded at or after it counts as after the inspection; a change before it does not. The check applies from that moment, on the same day.
  - Without a time, a change on the day itself stays "not checked", and the reason asks for the time.
- **Why:** the team may fly on the day it is inspected, so a swap that afternoon must raise the alert.
- **Consequences:** the app compares with the time a change was **recorded**. A swap made before the inspection but recorded after it raises an alert. **The inspection time is never changed to make it go away: it stays the time the inspection was really passed.** Such a late entry cannot be resolved today: the alert stays open, because the app has no honest record of when the swap was made (open question). Part changes should therefore be recorded as they are made, and before the time is entered. `CheckState.applies_from` is a moment instead of a date.
- **Alternatives rejected:** "not checked" for the whole day; a second time field only for the inspection.

## D75. The Rules pages (2026-12-29, Milestone 3b step 7)

- **Decision:**
  - The list groups instead of listing 105 equal rows: broken rules, then elimination and cannot-fly rules not checked, open; everything else closed by outcome. A filter or search gives one flat table.
  - Search folds the rules' text in Python at request time. There are about 105 rows, all loaded anyway, so no `search_text` column and no migration.
  - A rule's heading is its code in words ("Mass limit"); the summary is the lead. Rules have no title of their own.
  - "The team has been briefed" is the button for the conduct section and for six acts listed in `rules.status.BRIEFED` (D69).
  - Reading a page never runs a check. The "Record corrected" form is shown from the stored state; a test compares it with what the service accepts.
  - Confirmations are a new module (`rules/confirmations.py`); the reviewed services and checks are unchanged.
- **Alternatives rejected:** cards for every rule; a stored title or search column.

## D76. Banner, status light and save messages (2026-12-29, Milestone 3b step 8)

- **Decision:**
  - The banner and light are read by a context processor in two queries (`rules/banner.py`); no page runs a check.
  - "This breaks a rule" and "Rule no longer broken" come from a middleware that reads, after a POST that redirects, the alert events the person's own change caused. No service or view passes results on.
  - A rule with several alerts is called mended only when none is open.
  - "Not confirmed fixed" is a status of its own, counted apart in violet on the Rules page, in the light and in the banner's name. Red means broken now; such rules come first in the banner, so a phone's one line is never an unproven alert while another rule is broken (PO review).
  - On narrow bars the countdowns lose words, not size: "est." moves into the label, "Next" and "to go" go (PO review).
  - Up to 1600 px the status light shows icons and figures without words, and up to 1400 px no label either: the top bar is full. Its accessible name always has the words, and a tooltip shows them on hover and keyboard focus (PO decision, 2026-12-29).
- **Alternatives rejected:** returning the check results from every service to every view (would change the reviewed services); a banner loaded by script.

## D77. Rulebook versions: copy, edit, compare, activate, correct (2026-12-29, Milestone 3b step 9)

- **Decision:**
  - What a page showed is compared behind the guard with a fingerprint (a hash) of what is there now. An edit form covers its rule; the activation page covers the draft, the active version and the open alerts. No version column, so no migration.
  - A stale edit form keeps what was typed but stays refused until the page is opened again. Saving twice never overwrites another admin's change.
  - A correction changes a check in place, so an open alert stays with it. A new row would close an alert that nobody has shown to be fixed (D72). If the corrected check is met, the alert closes as "The rule was corrected".
  - In the active version only a check's limit and number of units can change. Its type, category, measurement and capability cannot: that would remove the check under another name. Adding a check is allowed.
  - A correction of the quote, pages, outcome (also "inferred" and "the officials decide") or checks withdraws the confirmation. Only corrections carry a reason, and the rule page lists them by it.
  - The activation tick is also required when an alert closes that will not surely come back: one "Not confirmed fixed", one the new version does not check, or one whose limit is raised.
  - A rule typed in the browser goes through the import's own checker.
  - The PDF's name and SHA-256 are typed, or filled in by the browser from a local file that is never sent. So for a copied version the hash is the admin's word; the import computes it.
  - Draft pages are for admins. The Activity page shows edits of a draft to the whole team: the rulebook is public, and the trail hides nothing.
- **Alternatives rejected:** last save wins; a file upload; a new check row for each correction.

## D78. What the 3b review added (2026-12-29, Milestone 3b step 10)

- **Decision:**
  - A mass over the limit names the weighed units on the aircraft as its data, heaviest first with their grams, besides the weighing if that is over too. They are stored with the check's result, so a result from before this change shows them after the next save or `check_rules`.
  - All eight outcomes show their Turkish term (D42) in the rule groups, the rule tables and on the rule page. Filters, forms and the comparison of versions keep the English label alone.
  - Rule events on the Activity page name the rule in words and link to it. A draft is linked for admins only, because its page is "not found" for others.
  - The quote test reads every file in `data/rules/` and the text next to the PDF each one names, so the 2027 file is tested without a code change.
  - The elimination and cannot-fly rules not checked are folded by section, one line each with "N not checked" (approved by Tunay; changes D75, where their rows stood open). Broken and not confirmed rules are never folded.
- **Alternatives rejected:** computing the parts when the page is read, which could show other parts than the ones the alert was raised for.

## D79. The score without a generator, and base values that are assumptions (2026-12-29, Milestone 3c, PO decision)

- **Decision:**
  - The generator of random fields moves from Must to Should and is not built in Milestone 3c. Its result would rest only on assumptions: a rank computed from invented bounds says something about the bounds, not about us.
  - The field we compare with is a preset (weak, typical, strong) or typed in. An admin edits each number on a page; each has its own source and its own status.
  - The search for published results of past years found rankings and names only: no box size, mass, time, drop distance or task score. So all starting numbers are judgement and start as `assumption` (D49). The links are in `docs/plans/milestone-3c.md`.
  - Real values are asked from a 2026 finalist team: `docs/score/questions-to-finalists.md`.
- **Alternatives rejected:** the generator as the last commit of this milestone; presets that look calibrated because they are round.

## D80. How we read what V7 leaves open in the score (2026-12-29, Milestone 3c, PO decision)

- **Decision:** the formulas of p. 62 apply as printed. Where V7 is silent, the readings S1 to S11 of `docs/plans/milestone-3c.md` hold until the organisers answer, and the page marks the figures concerned. The four that matter most are in the letter to the organisers:
  - S1: the payload is both payloads together, for us and for the best team.
  - S2: the empty mass is the highest unloaded mass reached in the competition (p. 41), for both tasks.
  - S3: our own drop at distance 0 gets the full points; a rival's gives everybody else 0.
  - S4: "all teams" are the teams of the fixed-wing category; payload and drops only from teams that flew Task 2, times only from successful teams.
- The box volume comes from two measurement types, `box_diameter` and `box_length`, logged at a setup test: V7 measures the outermost sizes of a cylinder (pp. 28, 29).
- **Alternatives rejected:** one payload only (nobody could then reach more than half of the 20 points); a volume typed in on the Score page, which has no date and no entry behind it.

## D81. "Total if both tasks succeed", and not logged is not failed (2026-12-29, Milestone 3c, PO decision)

- **Decision:**
  - The large number is labelled "Total if both tasks succeed". Under it: which field, no penalties, and how many values come from data, estimates and assumptions. It is not an expectation: nothing on the site knows how likely a success is.
  - A result that nobody logged is "not logged". The page then shows what the flight would score if it had succeeded, never 0. Only a logged failure, or a logged time over the task's limit, gives 0.
  - The same holds for the take-off, landing and detection results of a flight.
- **Alternatives rejected:** multiplying by a chance of success (one more guess); reading a missing result as a failure, which would punish an honest but short log entry.

## D82. The score formula's numbers belong to the rulebook version (2026-12-29, Milestone 3c step 2)

- **Decision:**
  - `rules.ScoreFormula` has one typed column per number; which formula they belong to is a code (`fixed_wing_2026`), and the formula itself is Python. The 2025 rulebook had the same weights but the penalty inside the bracket, so the structure cannot be shared by all years.
  - The database checks that the weights add up to the rulebook's own totals (10, 30, 70), so a typing error cannot be stored by the import, a copy or a migration.
  - Import, copy, comparison and audit go through the list of the table's columns. A test fails if a new column is not copied.
  - The rules file must have a `score`; `null` says on purpose that there is none. An import never removes a draft's formula.
  - Activating a version without a formula, when the old one had one, counts as something that gets weaker: the admin ticks that they have read it.
  - The V7 that is already active gets its numbers by a migration, found by the hash of its PDF.
- **Alternatives rejected:** JSON (no checks in the database); the numbers in code (a new year would need a release).

## D83. Base values and estimates (2026-12-29, Milestone 3c step 4)

- **Decision:**
  - A new app, `score`. `rules` never imports it.
  - `BaseValue` has one row per number (40), because each has its own source and status. The order within a quantity (weak, typical, strong, lowest realistic) spans several rows, so the service locks them all and checks them together.
  - The Activity page names a base value by its quantity ("changed the base values of Empty mass"): the audit target is the quantity, not one of its rows.
  - `Estimate` has one row per value of ours. Taking it back empties the row; nothing is deleted. The note stays out of the audit trail, which can never be corrected.
  - A value the formula divides by is refused at 0 by the database and by the service.
  - The role is read from the database inside the transaction, as the rules services do. The score services never take `RuleGuard`, so they cannot deadlock with a rule change.
- **Alternatives rejected:** a table with one column per field (no place for the source and status of each number); the starting numbers in code.

## D84. Reading our values and showing the total (2026-12-30, Milestone 3c step 5)

- **Decision:**
  - The score reads measurements and test results through the rule checks' own queries (`rules.checks.live_measurements`, `live_results`), so "latest" cannot differ between the two pages.
  - The empty mass from the parts counts the parts that are not payloads, and only when every one of them is weighed. The source line says how many parts that was, because a part that was never filed cannot be noticed.
  - While a value is missing, the large number is the floor ("At least"), which also takes a take-off or landing nobody logged as manual. Over the mass limit of the version there is no number at all.
  - The estimate form saves only the fields that were changed in it, so a page left open cannot put old values back.
- **Alternatives rejected:** a number that assumes something for a missing value; hiding the total until everything is entered (the first weeks would show nothing).

## D85. The parts are a floor, not the empty mass; a payload is two equal parts (2026-12-30, Milestone 3c, PO decision, changes D84)

- **Decision:**
  - Only a logged weighing of the unloaded aircraft is data for the empty mass. The weighed parts are a lower bound, because a part, the airframe for one, may not be in Inventory yet.
  - Without a weighing the member's estimate counts, or the parts sum if it is higher (labelled "estimate"). Without an estimate the value is missing, with the note "Parts weighed so far: … g". So filing a part can never improve the score.
  - A weighing lighter than the parts is treated the same way and the page asks for a new one: the aircraft cannot weigh less than what is on it.
  - The payload is read from the inventory only when exactly two payload units of the same mass are on the aircraft (p. 27). Otherwise it is missing and the note says why; a member's estimate still stands in.
- **Alternatives rejected:** the parts sum as data when every filed part is weighed (D84: it cannot see a part nobody filed); trusting a weighing below the parts sum.

## D86. Scenarios, flight scores and Compare (2026-12-30, Milestone 3c step 7)

- **Decision:**
  - A scenario stores everything the formula takes: our values, the success of each task, take-off and landing per task, detection, penalties, the best of the others and the five limits. Its values are written once; no service changes them. A copy is judged by the version active when it is saved.
  - A value left as the form showed it keeps its origin; a changed one is "entered by hand". The server works out again what the form started from; it does not believe the browser about an origin.
  - A flight takes its times, setup time, drops and results from its own entry only. Box, empty mass and payload come from our values when the entry has none, and the page says which. Today's Task 1 values never zero a flight that flew only Task 2.
  - `f8` not logged or Partial counts as a success and is said so. Take-off and landing not logged are assumed autonomous, and the score with a manual one is shown.
  - Compare has one field for all columns. Each column is still judged by its own rulebook's formula and limits.
- **Alternatives rejected:** storing totals (they are computed from stored values and a formula that cannot change); hidden form fields that carry each origin.

## D87. Two payloads that differ are still data; the field as one table (2026-12-30, Milestone 3c step 9, PO decision, changes D85)

- **Decision:**
  - Two weighed payloads on the aircraft are the payload, and their sum is data. Two real payloads never weigh exactly the same, so a difference is a note that gives it in grams ("V7 asks for equal payloads (p. 27)"), not a missing value. One payload, three or more, or one that is not weighed is still missing (D85).
  - The base values are one table with a row per item. Status, source and the edit form of each number open in a second row under the item; on a phone the item is folded.
- **Alternatives rejected:** a tolerance under which the payloads count as equal (V7 names none); a popover per number, which cannot reopen on a failed form without script.

## D88. Choosing the rulebook on the Score page (2026-12-30, Milestone 3c step 9)

- **Decision:** once two versions have a score formula, the Score page offers them (SPEC §10c, "the selected rulebook version"); the active one is the default. Drafts are left out, because their formula can still change. New scenarios and flights always use the active version, and the page says so.
- **Alternatives rejected:** a choice on every score page (a scenario already keeps its own version, and one flight judged by two rulebooks would need two columns).

## D89. The export is fit for the public from its first commit (2026-12-30, PO decision; Milestone 6; changes SPEC §10)

- **Decision:** the mirror starts private and becomes public, with its history, once the team really uses the site.
  - A log entry is exported only when somebody who may edit it ticked "Include in the export". It is off by default, for seeded entries too, and audited. The command prints how many it left out.
  - No names: the entry's subteam stands where SPEC had the author. No e-mail, audit data, deleted row, or free-text note of the inventory or progress rail.
  - Before a repository is opened, `docs/GOING_PUBLIC.md` is worked through.
- **Why:** git history is permanent. What a private mirror collects today is published on the day it is opened, so a filter added later comes too late.
- **Alternatives rejected:** exporting everything and cleaning up before going public (it means rewriting history); a choice per export run (nobody re-reads every entry each time).

## D90. A backup is one zip that was read back (2026-12-30, Milestone 6)

- **Decision:** `backup` copies the database with SQLite's backup API, then the uploaded files, into one zip with a manifest (size and SHA-256 of each file, code commit, last migrations).
  - The database is copied first: an upload writes its files before its rows, so every file the copy names is on disk.
  - The archive is built in a `.partial-…` folder beside its place and renamed only after `integrity_check`, `foreign_key_check` and a full read against the manifest.
  - If a file that a row names was already missing, the archive is kept, the command fails and no older archive is removed.
  - The newest 10 stay, and the newest of each of the last 6 months.
- **Why:** a name that ends in `.zip` then always means a complete archive, whatever interrupted the run.
- **Good to know:** `integrity_check` also evaluates the check constraints, and ours use the `REGEXP` function that Django adds to SQLite. A plain `sqlite3` program reports an error on it; the command registers Django's functions first.
- **Alternatives rejected:** copying the file (torn while someone writes); `dumpdata` (slow, and it needs the same code to load); encrypting the archive (a new dependency; an encrypted disk does it).

## D91. A restore goes into an empty folder, and `.env` switches the site (2026-12-30, Milestone 6)

- **Decision:** `restore_backup` never writes where data is. It unpacks into a new folder, checks it, and prints the two `.env` lines that make the site use it. It needs no database, so it works on a new computer.
- **Why:** a restore is run on a bad day. The old data is still there if the archive is the wrong one, and going back means restoring two lines.
- **Alternatives rejected:** replacing the live files after a question (one wrong answer loses data; an old SQLite journal beside the new file can damage it); a `--force` flag.

## D92. What the export's files look like (2026-12-30, Milestone 6)

- **Decision:**
  - One Markdown file per included entry, `log/YYYY/YYYY-MM-DD-<slug>-<id>.md`. The data at its top is written as JSON values, which are valid YAML, so no YAML library is needed and no title can break out of it.
  - The CSVs hold no free text but entry titles and configurations, part names, manufacturers and revisions, and the steps of the progress rail. Datasheet links stay out: they can lead to a private Drive.
  - An e-mail address in any text becomes `[e-mail removed]`, and the command names the file.
  - Rows are sorted in Python. The component list is too, on its page as well: databases order Turkish letters differently.
- **A test marks every text column of the database** and fails when a column that is not on the list reaches a file.
- **Alternatives rejected:** refusing to export when a text holds an address (one entry would stop the whole mirror); looking for people's names in the text (it cannot be done reliably, so the form asks the author to check).

## D93. How the export writes into its clone (2026-12-30, Milestone 6)

- **Decision:**
  - `.uav-export.json` marks the clone and lists every file of the last run with its SHA-256. The command changes and removes only these files, and stops before writing when one was changed by hand.
  - It refuses this repository, a folder in or above it, its worktrees, and any clone that shares a remote with it. `--init` marks a clone once, and only an empty one.
  - Commits carry the name "UAV Team Hub export" and an address that cannot exist, and their messages hold only counts. The command warns when another commit in the clone carries a person's address.
  - `--commit` and `--push` are separate; a push is never forced. Every run that changes, commits or pushes something new writes one audit event, `export.run`.
- **Why:** a commit publishes its author's e-mail, and deleting by folder could remove somebody's own file.
- **Alternatives rejected:** a Python git library (a new dependency; `git` is there); emptying the folder and writing it again (loses files that are not ours).

## D94. What stays open to readers of the export and of the CSV (2026-12-30, Milestone 6)

- **Decision (Tunay):**
  - Inventory, components and progress are always exported, with part names and masses. Competitors can read them once the repository is public; the guide on the export (`docs/guides/export.md`) and the checklist say so.
  - **Download CSV** on Test analysis holds the results of every live entry, included in the export or not: only signed-in, approved people reach it.
  - `uav-team-log` is created when the team starts using the site, not before.
- **Why:** the paper needs the parts and masses, and the team can already see every result in the app.

## D95. SITE_ENV has no default (2026-12-30, Milestone 7a)

- **Decision:** the site starts only with `SITE_ENV=local`, from the environment or `.env`. `local` refuses every host that is not this computer or a private network address. `production` is refused until Milestone 7b brings its settings.
- **Why:** `DEBUG` cannot tell a laptop from a server: a server with `DEBUG=True` is exactly the mistake to catch. Without a default, a forgotten value stops the site instead of relaxing it.
- **Error pages** are drawn without the request, so no context processor asks the database; they still work when the database is what failed. They follow the device's light or dark theme, not the account's.
- **Alternatives rejected:** `local` as the default (a server that forgot it would run with a laptop's settings); a separate settings module per place (two files that drift apart).

## D96. The demo runs on a copy that no real password opens (2026-12-30, Milestone 7a)

- **Decision:** `tools/demo.ps1` restores a fresh backup into a temporary folder and runs Django's own server from there, with `DEBUG` off and every setting only in that process. In the copy `prepare_demo` takes away every real password and session and adds four demo accounts with random passwords.
- **Why:** phones reach the laptop over plain `http`, so anything typed can be read. A copy also means that nobody can spoil the real data while trying things.
- **The guard:** `prepare_demo` works only in a folder with the script's marker file that also holds the database and `MEDIA_ROOT` in use, and never in the code folder.
- **Addresses:** the site listens on the hotspot's address only, never on all of them. On the laptop alone it uses `127.0.0.2`: cookies ignore the port, so on `127.0.0.1` the demo would sign you out of the real site.
- **The firewall rule** is the only step with administrator rights: this program, this address and port, from the hotspot's network. Its helper removes it when the script ends, however it ends; `-Clean` removes it after a restart of the computer.
- **Alternatives rejected:** the real database with a "demo mode" (one mistake reaches real data); a tunnel service (an account, and the data leaves the laptop); a self-signed certificate (every phone shows a warning).

## D97. The team approved the site (2026-12-31, team decision)

- **Decision:** the team has seen the site and will use it. Milestone 7b starts.
- **Why it is recorded:** 7b was held back until this decision (PO, 2026-12-30).
- **Follows from it:** the real export repository `uav-team-log` is created when the team starts using the site (D94), not now.

## D98. We enter the fixed-wing category, İHA, not SİHA (2026-12-31, team decision)

- **Decision:** the aircraft is built for the fixed-wing İHA category of the competition.
- **Effect on the site:** none in the code. The rulebook (D69), the score formulas (D80) and the project name are already those of the fixed-wing category. Nothing is built for SİHA or VTOL.
- **The team's reasons** belong in the project log, as a Decision entry that Tunay adds himself.

## D99. Two teammates deploy and run the site; Milestone 7b is a handover (2026-12-31, PO decision; changes the plan of 2026-12-30)

- **Decision:**
  - Two computer engineering students deploy the site and look after it: the team leader, who owns the VPS, and one more. Both have access to the server. The address is their own or the university's. We do not touch the server. System, web server, mail service and off-site backup are their choice.
  - We prepare the app so that they can deploy it safely with `docs/DEPLOY.md` alone. The guide separates musts from suggestions; the files in `deploy/` are examples.
  - What makes the site safe sits in the app wherever possible, not in the server's configuration: the start-up checks, the CSP, the limits, the rights on the audit table.
  - The real database reaches them over SFTP, or encrypted and by hand; never through git or a chat app. Secrets are created on the server.
  - The nightly backup runs as a Linux user of its own, so a break-in through the web process cannot read, change or delete the archives. The guide makes it a must, and the app refuses to start when it could write there.
  - `gunicorn` and `psycopg` are approved as dependencies. We open no Backblaze account and do not install WSL2 for now.
- **Why:** they have the server and the experience. An app that refuses to start with an unsafe setting protects the team whatever server it runs on.
- **What it costs:** whoever has root there can read and change everything, the audit table too (D17 protects against the app and its users, not against the people who run the server). The remedy is a second person with an encrypted copy: **Tunay** fetches it from the server and keeps the only private key; neither of the two gets it.
- **Alternatives rejected:** a new Debian server of our own (the plan of 2026-12-30: a machine for us to pay for and look after); deploying on that server ourselves (it hosts other things of the team leader's).

## D100. The site refuses to start with unsafe settings (2026-12-31, Milestone 7b)

- **Decision:**
  - `SITE_ENV=production` counts only from the process environment; `.env` is then not read. `config/site_env.py` checks the settings before every command and names the first one that is wrong, never a secret value.
  - `config/web.py` checks what only the web process may be judged by: it can write neither the code nor the backups, nor any folder above them, and cannot read the backups. The commands are not checked, because other users run them and may do more.
  - The CSP is sent by the app (`core/csp.py`). The snapshot tests load every page in Chromium with it and fail when it blocks something.
  - In production a traceback in the log has the places in the code and the kind of each error, not its text: that text can quote a form or a database row.
  - The cookies are called `__Host-…` on a server, because other sites may share its domain.
  - `requirements.txt` is what a server installs; tests and ruff moved to `requirements-dev.txt`.
  - "No account with this address" is no longer sent by mail, so nobody can make the site write to strangers.
- **Why:** somebody else sets up the server (D99). A site that starts with a hole in it looks the same as a safe one.
- **What it costs:** an error without its text takes longer to understand. The time, the place and the kind are there, and the same case can be repeated on a laptop.
- **Alternatives rejected:** warnings in the log (nobody reads them on a working site); django-csp (a dependency for one fixed header; Django 6 has it built in); masking only e-mail addresses in the error text (typed text can hold anything).

## D101. The visitor's address and the limits on requests (2026-12-31, Milestone 7b; settles D9 and D20)

- **Decision:**
  - `CLIENT_IP_HEADER` names one header, and it must hold exactly one address. `core/address.py` reads it for the audit trail and for allauth's limits alike. Without the setting, as on a laptop, only the connection's own address counts.
  - On a server a request without a readable address gets an error page, and the log says what to set.
  - 60 writes a minute per user, 10 of them with a body over 100 KB. The log's form is always sent as one that may hold files, so the size tells an upload from text. Somebody not signed in may send 1 MB, everybody else 41 MB. All of this is decided before the body is read.
  - The counter table may hold 100,000 rows: with Django's 300, a flood of failed sign-ins could push out the counters that should stop it.
- **Why:** a list of addresses (`X-Forwarded-For`) needs to know how many proxies to trust, and a wrong number lets a visitor write the audit trail's address. One address, set by the web server, cannot be misread.
- **Alternatives rejected:** counting proxies; leaving the size limit to the web server (somebody else configures it); django-ratelimit (it refuses our database cache).

## D102. Two database users, and the tests run as the site's (2026-12-31, Milestone 7b; carries out D17)

- **Decision:**
  - `uavhub_owner` owns the tables and migrates. `uavhub` runs the site: it may add and read audit events and nothing more there, owns nothing and is a member of no role. `deploy/postgresql.sql` creates both.
  - `core/privileges.py` lists the rights per app. `db_privileges` sets them after every migration and refuses a table nobody has decided about; `--check` compares what the user really can do, including rights that came through PUBLIC, another role or a single column. The web process makes the same comparison and does not start when anything is wrong.
  - `tools/postgres_tests.py` runs the whole test suite on a PostgreSQL of its own: the owner migrates, then every test connects as `uavhub`. So a forgotten right fails a test, not a save on the server.
- **Why:** the append-only rule in Python (D17) does not stop a query somebody smuggles in. The database does.
- **Good to know:** `uavhub` reads all tables and counters, so the backup needs no third user. PostgreSQL's log keeps no values of a failed statement, for these two users only.
- **Alternatives rejected:** triggers (D17); default privileges (a new table would get rights without a decision); a mock of the rights in the tests (it would show what we believe, not what PostgreSQL does).

## D103. Backups on PostgreSQL, made by a user without the site's secrets (2026-12-31, Milestone 7b; extends D90 and D91)

- **Decision:**
  - `backup` calls `pg_dump` and puts the dump into the same verified zip; the manifest has the format number 2 and the number of rows of every table. The rows are counted in the snapshot the dump uses, so people can go on saving. Sessions and the counters of the limits stay out.
  - `restore_backup --database` fills a new, empty database as `uavhub_owner`, all or nothing, and compares the rows. It refuses PostgreSQL's administrators and a database with anything in it.
  - `COMMANDS_ONLY=True` is for the jobs on a server. The checks of the database, the folders and DEBUG stay; the secret key, host names, mail and address header are not asked for. The key is then random and no host name is allowed. **The web process refuses to start with it**, even when all its own settings are there too.
  - The database sign-in we recommend is a password on `127.0.0.1`. The other way, by Linux user, needs a map in `pg_ident.conf`, because `uavhub-backup` is no database user.
  - `SECRET_KEY` and `EMAIL_HOST_PASSWORD` are read as they are. django-environ takes a value that begins with `$` for another setting's name, and about 1 in 50 keys made with Django's own command begins like that: the site then said the key was not set.
- **Why:** the user who makes the backups can read everything in them, but has no use for a key that signs links or a mail password. What it does not have, it cannot lose.
- **Alternatives rejected:** a third database user (`uavhub` can already read all it needs, D102); a check that is skipped for the command called `backup` (it would skip for `migrate` in the web process's settings as well); dummy secrets in the job's settings (they look like real ones).

## D104. `move_database` copies rows, not SQL, and compares every value (2026-12-31, Milestone 7b)

- **Decision:**
  - The models read the rows from one database and write them to the other in one transaction, exactly as they are: ids, dates, deleted rows. Then every value is read back and compared, and the id counters are set. Any difference undoes everything.
  - The target must be as a fresh `migrate` leaves it. The rows `migrate` put there are replaced, its few audit events too: they are replaced by the real trail in the same transaction. This is the only place that empties the audit table; it needs the owner of the tables, and a database in use is refused.
  - Both databases must have the same migrations. Sessions stay behind, so everybody signs in again.
  - The way back writes a new SQLite file, so the site can run on a laptop without PostgreSQL.
- **Good to know:** PostgreSQL stores JSON with its keys in an order of its own. The values are the same; no page or export depends on the order.
- **Alternatives rejected:** `dumpdata` and `loaddata` (no comparison, and signals and "last changed" dates need care); pgloader (another program on the server, and it does not know our types).

## D105. An archive from PostgreSQL also opens without PostgreSQL (2026-12-31, PO request, Milestone 7b; extends D103)

- **Decision:**
  - `backup` on PostgreSQL puts the database into the archive twice: the dump, and an SQLite copy that `move_database` writes and compares value by value. Both read the same snapshot, so they are from the same moment.
  - `restore_backup` chooses by the machine: with an SQLite `DATABASE_URL` it unpacks the SQLite copy, with PostgreSQL and `--database` it loads the dump. The other half is not unpacked.
  - If the SQLite copy cannot be made, the archive is kept without it, no old one is removed, and the command ends with an error.
  - The encrypted off-site copy is this same archive (`deploy/nightly.sh`). `tools/fetch_copies.ps1` fetches what is new and never overwrites a copy.
- **Why:** Tunay checks the copy every month and must be able to run the site from it when the server is lost, on a laptop that has only SQLite.
- **What it costs:** about eight seconds a night, and the database twice in each archive; today that is a few megabytes.
- **Alternatives rejected:** a second, separate SQLite archive in the nightly job (two archives that can differ, and two things to encrypt and to check); PostgreSQL on Tunay's laptop (one more program to keep, only for this).

## D106. The rehearsal runs the commands of the guide (2026-12-31, Milestone 7b)

- **Decision:**
  - `tools/rehearse.sh` takes the command blocks out of `docs/DEPLOY.md` by their name and runs them in order on a fresh Ubuntu machine of GitHub Actions. A block that is not rehearsed says why, and a test compares the guide, the script and the workflow.
  - It covers the install, the walls between the users, the nightly job, Tunay's copy opened with SQLite, a restore with the owner and modes of the uploads, the move from a laptop, an update and the way back, a killed process, and the sign-in by Linux user. A second job runs all tests on Linux with Python 3.12 and 3.14.
  - All data is invented. The workflow has no secret, may only read the repository, and starts for the branch `rehearsal`, for a version tag, or by hand.
  - `collectstatic` sets the modes 0644 and 0755 itself. Before, the files got the private modes of the uploads, and no web server under another user could have read them.
- **Why:** a guide that nobody has run is a guess, and a rehearsal with commands of its own proves only itself.
- **Not proven by it:** the certificate, DNS, the real mail service, Google sign-in, other systems than Ubuntu 24.04, and an update with a migration.
- **Alternatives rejected:** WSL2 (a big change to Tunay's laptop, D99); containers (no systemd, so the services and the walls between users would not be tested).

## D107. A job touches no folder its user may not enter (2026-12-31, found by the first rehearsal; extends D99)

- **Found:** on Python 3.12 the first `migrate` as `uavhub-owner` stopped with `PermissionError`. Django's check of `FILE_UPLOAD_TEMP_DIR` asks `Path.is_dir()` about a folder inside the site's own (0750). Up to Python 3.13 that call raises when the folder above is closed; since 3.14 it says False. Silencing `files.E001` hides only the answer: the check still runs.
- **Decision:**
  - With `COMMANDS_ONLY`, `FILE_UPLOAD_TEMP_DIR` is None, Django's own value for "not set". A job gets no uploads. `uavhub-owner` gets no access to the site's folder.
  - `backup`, `restore_backup` and `move_database` turn every refused file or folder into one sentence, and open the file they are given instead of asking whether it is there.
  - `core/tests/closed.py` runs a command with chosen folders closed and with the behaviour of Python 3.12, so the tests find this on any system and Python.
  - The rehearsal runs the blocks of the guide from a home folder that other users cannot enter, as on a real server.
- **Alternatives rejected:** the group `uavhub` for `uavhub-owner` (it would read every upload); a folder of its own for the job's uploads (nothing would ever be in it); Python 3.14 as a must (Ubuntu 24.04 has 3.12).

## D108. The rights of the code are set, not assumed (2026-12-31, found by the second rehearsal; extends D99, D106)

- **Found:** `uavhub` could write to `/opt/uav-hub/code`. GitHub builds its machines with `chmod -R 777 /opt`, and folders there carry an ACL. A default ACL is handed down to every new folder, also through `install -d -m 755`, and the umask does not count then. The site started all the same: `ProtectSystem=strict` shows the service a read-only disk, so `os.access` said no whatever the rights were.
- **Decision:**
  - The guide sets owner, ACL and rights of the code and the Python packages after the last new file, at the installation and at every update. The folders in `/opt`, `/srv` and `/etc` lose what they inherited before anything is put into them. Files for other users get their mode by name, so a strict umask does no harm either.
  - `/opt` and `/srv` themselves must be closed to everybody but root, but they belong to the whole server, and other projects may write there. The guide shows their state and changes nothing when it is safe. If not, it says what closing them can break, keeps the old rights for the way back, and leaves the decision to the person who runs the server (PO, 2026-12-31).
  - The start-up check also reads owner, mode and ACL, of the code and of the Python packages (`sys.prefix`). The sandbox protects only the service; a command run as `uavhub` outside it is not in the sandbox. It looks at the top folder and the ones above; every single file is the business of the next point.
  - `deploy/walls.sh` tries every wall before it fails, looks at every file of the code, and shows umask, rights and ACL where a wall does not hold. A missing user or path is a failure too: before, it counted as "refused".
  - The rehearsal gives `/opt`, `/srv` and, for the settings files, `/etc` an open default ACL, and runs the blocks with umask 077. It also opens the code folder on purpose, and the site must refuse to start.
- **Alternatives rejected:** other paths as the usual answer to an open `/opt` (11 files in `deploy/`, most blocks of the guide, and edited files stop the next update); a correction in the rehearsal only (a real server can have the same); no `ProtectSystem` (it is a second wall, not the reason for the gap).
- **Costs:** the package `acl` on the server.

## D109. The README is the way in, the guides hold the rest (2026-12-31, PO request)

- **Decision:** `README.md` serves three readers (a teammate, a developer, the people who deploy) in about 120 lines: what the site is, how to run and update it, and where to read on. How to use and look after each part is in `docs/guides/`, one file each. A test (`core/tests/test_docs.py`) finds links in our Markdown files that lead to no file or no heading, and guides that the index does not name.
- **Why:** the old README had grown to 341 lines with a history of the milestones, and the step with the `SECRET_KEY` had ended up below the guide on the score.
- **Not checked:** web addresses (the tests use no network) and the copied skills in `.claude/`. Finished plans and QA reports keep their mentions of the old README: they describe that day's work.
- **Alternatives rejected:** a documentation site (one more tool to build and host for ten short pages).

## D110. 30 sign-ups an hour from one address (2026-12-31, PO decision; changes D20)

- **Decision:** the limit goes from 10 to 30 an hour per internet address. The other limits stay.
- **Why:** the team now has 10 people. In one room they share one address, and a form with a mistake counts as well, so a few typing errors locked out the last ones for up to an hour.
- **What it costs:** little. Nobody can read anything before the address is confirmed and an admin has approved the account.
