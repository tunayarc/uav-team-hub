# UAV Team Hub — specification

Status: v0.1, 2026-12-05. Product owner: Tunay. Priorities use MoSCoW: **M**ust, **S**hould, **C**ould, **W**on't (this version).

## 1. Purpose

One private site the whole UAV team uses instead of Capella, spreadsheets and chat threads:

- see the system architecture (four Arcadia layers) and how every part traces to requirements;
- track progress bottom-up along the V-model, with review gates;
- record what was done, why, and what happened (the project log), as raw material for the engineering paper;
- turn test entries into capability statistics;
- keep an inventory of every part with photos, specs, datasheet and mass, feeding the mass budget;
- know who did what, when and why (audit).

The prototype `docs/prototype/index.html` shows all of this working in one page. The web app must keep its behaviour, and add real users, a database, audit, images on disk and export. Its look follows `docs/DESIGN.md` (D30).

## 2. Users and roles

About 8 team members, plus possibly an academic advisor.

| Role | Can |
|---|---|
| `viewer` | read everything |
| `member` | viewer + tick/untick progress items, add/edit own log entries, add/edit inventory, upload images |
| `admin` | member + approve accounts, change roles, edit others' entries, edit the architecture model, run imports/exports |

- **M** Authentication with **django-allauth**. Two ways to sign in:
  - **Google** ("Sign in with Google"), any Google account. Credentials (client id/secret) come from environment variables; the site works without them and hides the Google button until they are configured.
  - **Email + password**, restricted to **@metu.edu.tr** addresses, with **mandatory email verification**: the account cannot be used until the link in the verification email is clicked.
- **M** Both ways require **first name and last name** (Google sign-up pre-fills them; the user confirms). Names are shown everywhere a person is credited ("Tunay Arıcı"), so names must support Turkish characters. The email is the login identifier; there is no username.
- **M** **Every new account, either way, is inactive until an admin approves it**; the admin chooses the role on approval.
- **M** Logout and password change via allauth. Password reset by email: **S**. Locally the console email backend prints every email (and its links) in the terminal.
- **M** An admin can deactivate a user; their history stays.
- **W** Other SSO providers.

## 3. Audit (who did what, when, why)

- **M** Model `AuditEvent`: `id, at (server UTC), actor (FK user), action (code), target_type, target_id, before (JSON), after (JSON), reason (text, may be empty), ip (optional)`.
- **M** Written in the same database transaction as the change it records (service-layer helper, not signals sprinkled around).
- **M** Append-only: no edit/delete in UI or admin; admin shows it read-only.
- **M** A **reason is required** for: unticking a progress item, deleting anything, editing someone else's log entry, changing a user's role.
- **M** An "Activity" page: newest first, filter by person, action type, date range; each row links to its target. Shown as the day-grouped timeline (DESIGN.md §5): related events (same person, same target, within 2 minutes) read as one sentence; each event opens in place with every field change, the reason, actor and target, the full local time, and the IP for admins; each event has its own address `/activity/<id>/` (D37).
- **S** Each object page shows its own history (its audit events).

## 4. Architecture model (from `data/model.json`)

The model contains: 4 layers (`oa, sa, la, pa`) with nodes (id, label, x, y, w, h, kind, description, `to` = allocation links to the next layer, `r` = requirement ids, `st` = custom/tbd/opt) and edges (from, to, label, optional `neg`); requirements (id, text, rationale, method T/A/I/D, source, function ids); MOE; TPM; ConOps; off-nominal scenarios; phases with items and review gates; capabilities; glossary; audit notes.

- **M** Management command `import_model data/model.json`: idempotent (re-running updates, never duplicates; ids are the natural keys).
- **M** Architecture page identical in behaviour to the prototype: V-model figure, layer tabs, SVG diagram drawn client-side from JSON served by the page, click to select, highlighted flows, details card, traceability chips across layers, allocation check (orphan functions, purposeless components, components without physical node, hardware without logical component), per-layer extras (MOE + ConOps on OA, requirements + TPM on SA, accuracy budget on LA, ICD on PA).
  - Reuse the prototype's drawing JavaScript; move it into static files. Its CSS is redone on the tokens of `docs/DESIGN.md` (layer colours from the Arcadia family).
- **M** Each PA node shows how many inventory part types are linked to it, and lists them in its details card.
- **S** The TPM "Current" column is computed: loaded mass from installed inventory units; payload fraction when payload mass is known.
- **C** Admin can edit nodes, edges and requirements through Django admin; every edit audited. A model "version" number increments on each change.
- **W** Graphical drag-and-drop model editor.

## 5. Progress rail

- **M** Phases and items from the model, shown bottom-up with review gates, as in the prototype; overall percentage in the header.
- **M** Ticking stores `checked_at` (server time) and `checked_by`; the rail shows date and name.
- **M** Unticking requires a reason (audit).
- **M** Members can add extra items to a phase; delete (soft) requires a reason.
- **S** Each item can link to a model node ("show") and to log entries that evidence it.

## 6. Project log

Entry fields: date (of the event, editable), type (`test`, `decision`, `issue`, `change`, `analysis`), title, text (free, Turkish or English), configuration (free text, e.g. "airframe Rev B, param set 3"), linked model element (optional), capability results (0..n of capability → `success|partial|failed`), images (0..n), language tag (`tr|en`), author (= creator), created/updated timestamps.

- **M** Create, edit (own entries; admins any, with reason), soft delete with reason.
- **M** Language tag auto-detected on save (Turkish characters or common Turkish words → `tr`), user can override. Filter "Needs translation" = `lang = tr`.
- **M** Filters: type, author, language, capability, date range; Turkish-aware full-text search over title, text, configuration.
- **M** Capability status panel: latest result per capability.
- **S** Up to 6 images per entry, shown as a gallery.
- **S** Markdown in the text field, rendered safely (sanitized).
- **C** Entry templates for "flight test" and "bench test" pre-filling sections (setup, procedure, result, next step).

## 7. Test analysis

- **M** Computed from log entries, per capability: attempts, successes, partials, failures, success rate, current success streak, first success date, last attempt date; headline numbers as in the prototype.
- **M** Team rule setting: N consecutive successes = "verified" (default 3); capabilities meeting it are marked verified.
- **S** Time chart per capability (result over date).
- **S** CSV export of all capability results.

## 8. Inventory

Two levels: **part type** (e.g. "Cube Orange+") and **unit** (each physical piece, e.g. battery #2), so each unit keeps its own history.

Part type: category (code list: fc, compute, sensor, camera, radio, motor, esc, prop, battery, servo, power, airframe, mech, gcs, other), name, manufacturer, make/buy (`cots|custom`), revision (for custom parts), mass per unit in grams (measured), linked PA node, specs ("Key: value" lines, stored as ordered key/value rows), datasheet link (https only) and/or uploaded datasheet PDF, notes, images.

Unit: label, status (`stock|installed|ordered|faulty|retired`), notes, optional serial number; **S** cycle counter for batteries.

- **M** CRUD for part types and units; deletes soft with reason; all audited.
- **M** "To verify" badge when mass, datasheet or manufacturer is missing.
- **M** Mass budget: sum of mass × installed units versus 4000 g MTOW, margin, list of installed parts not yet weighed. Shown on the inventory page and fed into the TPM table.
- **M** Search (Turkish-aware) and category filter.
- **S** Uploaded datasheet PDFs stored privately (served only to logged-in users).
- **S** Custom parts: revision history (Rev A → Rev B) with designed versus measured mass.
- **C** Link units to log entries ("used in flight test 2026-12-20").

## 9. Images and files

- **M** Images re-encoded with Pillow: EXIF/GPS removed, longest side ≤ 1600 px, quality ~80, plus a ≤ 400 px thumbnail. Original never kept.
- **M** Content-type validated from the file bytes; max upload size 15 MB; reject non-images.
- **M** Media stored under `MEDIA_ROOT`, served only to logged-in users (no public URLs).

## 10. Export to GitHub (one-way mirror)

The database is the source of truth; the GitHub repo is a readable, versioned copy for the paper.

- **S** Management command `export_log <dir>` writes:
  - `log/YYYY/YYYY-MM-DD-<slug>.md` per entry, with YAML front-matter (id, date, type, author, lang, capabilities, configuration, model element) and the text;
  - `images/<entry-id>/…` copies of entry images;
  - `data/test-results.csv`, `data/inventory.csv`, `data/progress.csv`;
  - ASCII-only file names (Turkish letters transliterated).
- **S** The command can then `git add/commit` in that directory (it must be a separate clone, e.g. `uav-team-log`), one commit per export run with a summary message. Pushing is a separate explicit flag.
- **C** Scheduled export (cron on the server).
- **W** Two-way sync.

## 10a. Calendar, countdowns and search (added 2026-12-05, PO decision)

- **M** Model `Deadline`: name, kind (`official` competition stage | `team` milestone), start date, end date (optional, for ranges), optional time of day, status (`estimated` | `official`), note, order; soft delete with reason. A competition stage's time is Turkish time (Europe/Istanbul, as TEKNOFEST publishes it); a team milestone's is local time. When the two clocks differ, both are shown (D35). Admins add, edit and delete on the Calendar page, every change audited; everyone signed in reads it.
- **M** Seeded with the competition's 2026 calendar shifted to 2027 and marked Estimated (D32).
- **M** Every signed-in page shows the two countdowns (next deadline, competition T−N) and the phase bar, advancing with today's date (DESIGN.md §6). The phase bar is one thin line with a "Next" label; a chevron opens the full list (D36).
- **M** One global search (people now; requirements and model elements in M3, log entries in M4, parts in M5), Turkish-folded (rule 6).
- **M** Light and dark follow the device until the user picks one; the choice is stored on the account (D31).

## 11. Non-functional

- **M** Runs locally with the commands in `CLAUDE.md` on Windows, macOS and Linux.
- **M** Times are stored in UTC and shown in the team's local time, Northern Cyprus (`Asia/Famagusta`: UTC+2 in winter, UTC+3 in summer). Day boundaries (Activity's date filter, "Today", countdowns) are local days (D35).
- **M** Performance budget (DESIGN.md §10): no JS framework; CSS + JS under 100 KB gzipped; at most two font families, latin and latin-ext subsets, only the weights used, preloaded, `font-display: swap` with metric-matched fallbacks; no layout shift on load; usable before any JS runs; motion only on transform and opacity, under 200 ms. Checked by `core/tests/test_budget.py`.
- **M** Works on a phone (DESIGN.md: tab bar, compact top bar and phase strip, one-tap New entry), light and dark mode.
- **M** Basic accessibility: keyboard reachable controls, labels on inputs, visible focus, sufficient contrast.
- **M** Tests: permission checks for every write view, audit written for every change (asserted as the events the action added, never by emptying the trail: D38), Turkish fold function, import idempotency, mass budget arithmetic, test-analysis statistics.
- **M** `python manage.py check --deploy` clean when `DEBUG=False` settings are used (secure cookies, HSTS configurable, allowed hosts from env).
- **S** Backup: management command `backup` that copies the SQLite file (using SQLite's backup API) and media into a dated archive.
- **W** Real-time multi-user editing, notifications, mobile app.

## 12. Milestones (build in this order)

1. **Skeleton.** Django project, settings from env, `.gitignore`, `requirements.txt`, ruff, pytest, base template with the prototype's CSS tokens, English navigation (Architecture · Project log · Test analysis · Inventory · Glossary · Activity). README with run steps.
2. **Users and audit.** Custom user model (first/last name required) created **before the first migration**; registration with admin approval; roles; `AuditEvent` and the audit service helper; Activity page. Tests.
3. **Model import and architecture page.** Model tables, `import_model`, architecture page reusing the prototype JS/CSS, progress rail with tick/untick + reason. Tests.
4. **Project log and test analysis.** `import_seed` for the prototype's log, checks and inventory; log CRUD, filters, search, language tag; analysis page. Tests.
5. **Inventory and images.** Part types, units, specs, mass budget, image pipeline, PA links, TPM current value. Tests.
6. **Export and backup.** `export_log`, CSV exports, `backup`. Tests.
7. **Hardening for the server.** Production settings, `check --deploy`, deployment notes in `docs/DEPLOY.md` (gunicorn + nginx or the IEEE server's stack, decided later). The app's database user gets no UPDATE/DELETE privilege on the audit table (DECISIONS D17).

Each milestone is done when: tests pass, ruff is clean, the app runs, README is current, and Tunay has seen it in the browser.

## 13. Out of scope for now

Flight-data (ArduPilot `.bin`) analysis, CAD viewers, chat, notifications, any public page, any connection to the aircraft.
