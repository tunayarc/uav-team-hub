# UAV Team Hub — specification

Status: v0.2, 2026-12-06 (v0.1: 2026-12-05). Product owner: Tunay. Priorities use MoSCoW: **M**ust, **S**hould, **C**ould, **W**on't (this version).

## 1. Purpose

One private site the whole UAV team uses instead of Capella, spreadsheets and chat threads:

- see the system architecture (four Arcadia layers) and how every part traces to requirements;
- track progress bottom-up along the V-model, with review gates;
- record what was done, why, and what happened (the project log), as raw material for the engineering paper;
- turn test entries into capability statistics;
- keep an inventory of every part with photos, specs, datasheet and mass, feeding the mass budget and the component list;
- know who owns each part of the architecture and how far it is (ownership and node progress);
- know at once when the aircraft or our records break a competition rule (rules and violation alerts);
- estimate the competition score and where the next points come from (score);
- keep analyses and simulations with their inputs, outputs and conclusions;
- know who did what, when and why (audit).

The prototype `docs/prototype/index.html` shows all of this working in one page. The web app must keep its behaviour, and add real users, a database, audit, images on disk and export. Its look follows `docs/DESIGN.md` (D30).

## 2. Users and roles

10 people. An academic advisor, if there is one, is counted: the rulebook allows at most 10 (rule `team-size`).

| Role | Can |
|---|---|
| `viewer` | read everything |
| `member` | viewer + tick/untick progress items, add/edit own log entries, add/edit inventory, upload images, set the owner of model nodes and interfaces (§4), choose which own log entries go into the export (§10), confirm rule compliance (§10b), save score scenarios (§10c), add/edit own analyses (§10d) |
| `admin` | member + approve accounts, change roles, edit others' entries, edit the architecture model, import or edit rulebook versions, edit the score's base values (§10c), run imports/exports |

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
- **S** The TPM "Current" column is computed: loaded mass from inventory units "on aircraft" (§8); payload fraction when payload mass is known.
- **C** Admin can edit nodes, edges and requirements through Django admin; every edit audited. A model "version" number increments on each change.
- **W** Graphical drag-and-drop model editor.

### 4.1 Ownership and node progress (added 2026-12-06, PO decision; Milestone 3; D41)

- **M** Each LA and PA node, and each PA interface (edge), can have an **owner subteam** and optionally an **owner person**. Members and admins set and change them; every change is audited. An interface has one owner.
- **M** People inherit the nodes of their subteam: "my nodes" are the nodes owned by me or by my subteam.
- **M** **Node progress** is computed, never entered: progress-rail items linked to the node (ticked / total) and, where capabilities are linked, their latest test results. Status: not started (nothing ticked or passed), in progress, done (everything ticked and every linked capability's latest result a success).
- **M** Diagram filter: **Everyone / Me / a chosen subteam**. Non-matching nodes are dimmed, not hidden. Each node shows its progress (e.g. "2/3") with a status colour (not started, in progress, done; DESIGN.md colour families).
- **M** The details card shows the owner subteam, the owner person and the open items.
- **M** The ICD table gains an **Owner** column (one owner per interface).

## 5. Progress rail

- **M** Phases and items from the model, shown bottom-up with review gates, as in the prototype; overall percentage in the header.
- **M** Ticking stores `checked_at` (server time) and `checked_by`; the rail shows date and name.
- **M** Unticking requires a reason (audit).
- **M** Members can add extra items to a phase; delete (soft) requires a reason.
- **S** Each item can link to a model node ("show") and to log entries that evidence it.

## 6. Project log

Entry fields: date (of the event, editable), type (`test`, `decision`, `issue`, `change`, `analysis`), title, text (free, Turkish or English), configuration (free text, e.g. "airframe Rev B, param set 3"), linked model element (optional), capability results (0..n of capability → `success|partial|failed`), measurements (0..n of measurement type → value, from the registry in §10e; plus free key/value/unit rows for information only), images (0..n), language tag (`tr|en`), "Include in the export" (off by default, §10), author (= creator), created/updated timestamps.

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

Unit: label, location/status (`on_aircraft|ground|spare|ordered|faulty|retired`), notes, optional serial number; **S** cycle counter for batteries. `on_aircraft` replaces the earlier "installed" and `spare` the earlier "stock"; `ground` is equipment that is used but does not fly (RC transmitter, GCS laptop, ground radio, charger). `import_seed` maps the prototype's values (installed → on_aircraft, stock → spare) (D44).

Part type also has **in use** (yes/no, with a note why when no): parts in use form the project's component list (bill of materials); parts not in use stay in the inventory, greyed out (added 2026-12-06, PO decision; Milestone 5).

- **M** CRUD for part types and units; deletes soft with reason; all audited.
- **M** "To verify" badge when mass, datasheet or manufacturer is missing. A part that is not in use is not counted or listed as "To verify"; its own page still shows what is missing (D68).
- **M** Mass budget: sum of mass × units **on aircraft** versus the limit of the active rulebook version (4000 g in 2026 V7; no margin is shown while no version is active), margin, list of on-aircraft parts not yet weighed. Shown on the inventory page and fed into the TPM table and the take-off mass rule check (§10b). Ground, spare and other units never count.
- **M** **Component list** view: in-use part types grouped as **On aircraft** and **Ground equipment**, with unit counts and masses; CSV export.
- **M** Search (Turkish-aware) and category filter.
- **S** Uploaded datasheet PDFs (Milestone 5, D63): up to 5 per part type, 20 MB each, with a title and a source (`official|compiled`). Stored as uploaded and privately; downloaded as an attachment by signed-in, approved users, never shown inline. A live document clears "To verify: datasheet", as a link does.
- **S** Custom parts: revision history (Rev A → Rev B) with designed versus measured mass.
- **C** Link units to log entries ("used in flight test 2026-12-20").

## 9. Images and files

- **M** Images re-encoded with Pillow: EXIF/GPS removed, longest side ≤ 1600 px, quality ~80, plus a ≤ 400 px thumbnail. Original never kept.
- **M** Content-type validated from the file bytes; max upload size 15 MB; reject non-images. Exceptions: datasheet PDFs of part types (§8), up to 20 MB each (D63), and the input and output files of analyses (§10d), up to 200 MB each (D45).
- **M** Media stored under `MEDIA_ROOT`, served only to logged-in users (no public URLs).

## 10. Export to GitHub (one-way mirror)

The database is the source of truth; the GitHub repo is a readable, versioned copy for the paper. It starts private and becomes public, with its git history, once the team really uses the site: every export is fit for the public from the first commit (D89; checklist in `docs/GOING_PUBLIC.md`).

- **M** Each log entry has a choice **"Include in the export"**: off by default, set by whoever may edit the entry, audited. Nothing of an entry without it is exported: no text, photo or test result. The command prints how many entries it left out.
- **M** No person's name, e-mail, audit data, deleted entry or free-text note of the inventory or progress rail is exported.

- Inventory, components and progress are always exported, with part names and masses (PO decision 2026-12-30, D94).
- **S** Management command `export_log <dir>` writes:
  - `log/YYYY/YYYY-MM-DD-<slug>-<id>.md` per included entry, with YAML front-matter (id, title, date, type, subteam, flight, lang, capabilities, measurements, other values, configuration, model element) and the text;
  - `images/<entry-id>/…` copies of the included entries' images;
  - `data/test-results.csv`, `data/inventory.csv`, `data/progress.csv`, `data/components.csv`;
  - `analyses/…` (§10d): each record's text and conditions, its CSV files and small images; large files listed by name, size and sha256, never copied;
  - uploaded datasheet PDFs are left out: they are third-party documents (D63);
  - ASCII-only file names (Turkish letters transliterated).
- **S** The command can then `git add/commit` in that directory (it must be a separate clone, e.g. `uav-team-log`), one commit per export run with a summary message. Pushing is a separate explicit flag.
- **C** Scheduled export (cron on the server).
- **W** Two-way sync.

## 10a. Calendar, countdowns and search (added 2026-12-05, PO decision)

- **M** Model `Deadline`: name, kind (`official` competition stage | `team` milestone), a "technical inspection" mark for our team's inspection day (team dates only, at most one live; §10e), start date, end date (optional, for ranges), optional time of day, status (`estimated` | `official`), note, order; soft delete with reason. A competition stage's time is Turkish time (Europe/Istanbul, as TEKNOFEST publishes it); a team milestone's is local time. When the two clocks differ, both are shown (D35). Admins add, edit and delete on the Calendar page, every change audited; everyone signed in reads it.
- **M** Seeded with the competition's 2026 calendar shifted to 2027 and marked Estimated (D32).
- **M** Every signed-in page shows the two countdowns (next deadline, competition T−N) and the phase bar, advancing with today's date (DESIGN.md §6). The phase bar is one thin line with a "Next" label; a chevron opens the full list (D36).
- **M** One global search (people now; requirements and model elements in M3, log entries in M4, parts in M5), Turkish-folded (rule 6).
- **M** Light and dark follow the device until the user picks one; the choice is stored on the account (D31).
- **C** An optional **Dracula** theme (the MIT-licensed Dracula palette) as a fourth choice in the account menu: Device / Light / Dark / Dracula, never the default. Built by `docs/design/tokens.py` as a dark variant: its hues mapped onto our meaning families so that no two families share a hue, every text colour at 4.5:1 and every control edge at 3:1. DESIGN.md gains it when it is built (later; added 2026-12-06, D46).

## 10b. Rules and violation alerts (added 2026-12-06, PO decision; Milestone 3b; D42, D43, D69–D72)

Source: the official rulebook, `docs/rules/2026/2026_IHA_Yarismalari_Sartnamesi_TR_V7.pdf` (V7, cited by its printed page numbers). It is the only authority (D50). The team's summary (`IHA_Sabit_Kanat_Kurallar_ve_Puanlama_Ozeti_2026.pdf`), the image-only excerpt with the report and video guides (`IHA_sartname_kriterleri_v2.pdf`) and the skill `.claude/skills/teknofest-iha-sabit-kanat-kurallari` help to find a rule; they never decide one.

- **M** **Rules are data, not code.** Each rule: id, rulebook page, English summary, original Turkish text, outcome category, linked requirements and tests.
  - Outcome categories are language-neutral codes; the UI shows the Turkish term next to the English label, because the team uses the Turkish words (D42; the list is ours, V7 has none): `eliminated` (ELEME), `cannot_fly` (UÇAMAZ), `loses_attempt` (UÇUŞ HAKKI KAYBI), `flight_failed` (UÇUŞ BAŞARISIZ), `mandatory` (ŞART), `task_chain` (GÖREV ZİNCİRİ), `score_loss` (PUAN KAYBI), `penalty` (CEZA).
  - A rule whose own page names no consequence is `mandatory`. Where the outcome follows only from the general clause on p. 61, the rule says "inferred" (D69).
- **M** **Compliance** per rule: `compliant`, `at_risk` or `not_checked`. Derived from linked test results and site data where possible; otherwise confirmed by a member with a note (audited). The list shows elimination-risk rules first.
- **M** **Violation alerts** (the most important feature of this section):
  - A rule can have an **automatic check** over site data. A check is one of a small set of check types written in code (e.g. "on-aircraft mass at most N g"); its parameters (limit, unit, which data) are data and belong to the rulebook version. Examples:
    - take-off mass with the heaviest payload set > 4000 g → eliminated (p. 61; exactly 4000 g is allowed);
    - more than one camera on the aircraft → eliminated (p. 61);
    - a different motor, ESC or propeller after technical inspection → eliminated;
    - a logged setup time over 8 min → loses the flight attempt;
    - a failsafe test failed or slower than 5 s → cannot fly.
  - A rule that data cannot check is confirmed by a member. An unconfirmed elimination rule shows a "not checked" warning in the violet of "Partial" (D71).
  - When a check of an **eliminated** or **cannot fly** rule fails, every page shows a prominent red banner at the top. Every other failed check shows in the status light and on the Rules page only (D70). The banner names the consequence, the offending value, the limit and the rulebook page, e.g. "ELIMINATED (ELEME): take-off mass 4120 g, limit 4000 g, 2026 V7, pp. 34 and 61". Clicking it opens the rule and the data that triggered it.
  - Alerts cannot be dismissed: they clear only when the data shows that the rule is met. If the evidence disappears (an entry deleted, a mass emptied), the alert stays open as "Not confirmed fixed" (D72). An admin can close one as "Record corrected", with a reason, only when the data meets the rule and just its history keeps it open (D73). Raising and clearing are audited. Sorted by severity (eliminated and cannot fly first). The top bar shows all of them, of every outcome, as status lights.
  - Banners and status lights are in-app only: no email or push (§13).
- **M** **Rulebook versions** (2026, later 2027): rules, checks and score formula coefficients belong to a version. Admins import or edit a new version; old versions stay readable, with a diff of what changed.
- A check needs its data to exist. Checks over inventory (mass, cameras, part changes) work once Milestone 5 has run; checks over log measurements (setup time, failsafe reaction) once Milestone 4 has. Until then the rule shows "not checked". §10e defines the data the checks read.

## 10c. Score (added 2026-12-06, PO decision; Milestone 3c)

A separate tab from Rules: a decision tool that applies the selected rulebook version's score formulas.

- **M** **Our values**: prefilled from the mass budget, test entries and flight entries; values that are missing are entered by hand and labelled "estimate". The storage box's diameter and length are two measurement types (§10e).
- **M** **Base values** (the competitors' and best team's values that the relative formulas need):
  - **Presets**: two or three fields (e.g. weak, typical, strong), calibrated on published past results where available, otherwise derived from rulebook limits.
  - **S** **Generator** (was Must; PO decision 2026-12-29, D79: its result would rest only on assumptions; not in Milestone 3c): plausible random fields within per-category bounds (rulebook limits plus engineering judgement, e.g. no 1 s or 20 min laps), run as a Monte Carlo of e.g. 1000 simulated fields. It shows our score as a distribution and an estimated rank percentile, not as one number.
  - **Manual entry.**
  - Preset values, and later the generator's bounds, are data that admins edit (audited), each with a source note and a status: `assumption` (the default, shown with a visible badge) or `calibrated` (based on published results or our own measurements). Changing them never needs code.
- **M** **Flight simulation**: the competition score each logged test flight would have earned, computed from its results. A result that was not logged is not a failure: without a figure-eight result the page shows "not logged" and what the flight would score if it succeeded; only a logged failure gives 0 (D81). Scenarios and flights can be saved and compared side by side over time.
- **S** **Improvement advice**: the sensitivity of the total to each input, as "points gained per realistic improvement" (e.g. −100 g empty mass, −1 m error on the 2×2 drop), sorted by gain, with the formula behind each number visible.
- **M** Every figure says whether it comes from data, an estimate or an assumption. The total is shown out of 110, with a per-item breakdown. It is called "Total if both tasks succeed", never "expected"; under it stand the field, "no penalties", and how many values come from data, estimates and assumptions (D81).

## 10d. Analyses and simulations (added 2026-12-06, PO decision; priority Should; Milestone 8)

- **S** Each record:
  - type: `airfoil`, `wing`, `aircraft`, `structural`, `wind_tunnel` or `other`;
  - tool and version (e.g. XFLR5, XFOIL, OpenVSP/VSPAERO, AVL, OpenFOAM, FreeCAD FEM);
  - conditions: Reynolds number, Mach, speed, alpha range, mesh notes, plus free key/value rows;
  - input files, output files, images, videos;
  - links to model elements, requirements and inventory part revisions;
  - conclusion, author, dates.
  - Every change is audited.
- **S** Files are private (signed-in users only). Uploads up to 200 MB each (D45). Longer videos are external links (unlisted YouTube or Drive) with a title.
- **S** Polar CSV files (alpha, CL, CD, CM) are plotted as CL–CD and CL–alpha, and several analyses can be overlaid for comparison.
- **S** Export (§10): only text, CSV and small images go to the GitHub mirror; large files are listed by name, size and sha256.

## 10e. Data for the rule checks and the score (settled 2026-12-06, PO decision; D47–D49)

- **M** **Measurement types** are a registry (data, admin-edited, audited): code, English label, unit. The first set, with the additions of Milestone 3b:
  - `setup_time` (s);
  - `failsafe_reaction` (s);
  - `lap_time` (s);
  - `drop_error_2x2` (m);
  - `drop_error_4x4` (m);
  - `takeoff_mass` (g): loaded, with the heaviest payload set; the only weighing the 4 kg limit reads;
  - `takeoff_mass_unloaded` (g): Task 1, without payloads; never counts for the limit;
  - `prep_time`, `task1_time`, `task2_time`, `power_cut_time` (s);
  - `max_altitude` (m);
  - `box_diameter`, `box_length` (mm): the storage box's outermost measures, for the score (Milestone 3c, D80).
- **M** A test or flight log entry carries measurements: a type chosen from the registry, a value, and the unit given by the type (§6). Rule checks (§10b) and the score (§10c) read **only** these typed measurements. Free extra key/value/unit rows are allowed for information; nothing computes with them. (D47)
- **M** **Technical-inspection date:** each team is inspected on its own day, so it is a **team** calendar date marked "technical inspection", entered by an admin; at most one live date carries the mark. Part changes (a motor, ESC or propeller unit coming on or off the aircraft) come from the inventory's audit trail. Its time of day is when the inspection was passed, in local time: changes from then on count as after it. Without a time, a change on the day itself is "not checked". With no date set, the check shows "not checked". (D48, D74)
- **M** The score's base values all start as `assumption`: no calibrated past results are known. The search in Milestone 3c found no published values that could be used (D49, D79).
- Score formulas: their structure is code per rulebook version, their coefficients are data (§10b).

## 11. Non-functional

- **M** Runs locally with the commands in `CLAUDE.md` on Windows, macOS and Linux.
- **M** Times are stored in UTC and shown in the team's local time, Northern Cyprus (`Asia/Famagusta`: UTC+2 in winter, UTC+3 in summer). Day boundaries (Activity's date filter, "Today", countdowns) are local days (D35).
- **M** Performance budget (DESIGN.md §10): no JS framework; CSS + JS under 100 KB gzipped; at most two font families, latin and latin-ext subsets, only the weights used, preloaded, `font-display: swap` with metric-matched fallbacks; no layout shift on load; usable before any JS runs; motion only on transform and opacity, under 200 ms. Checked by `core/tests/test_budget.py`.
- **M** Works on a phone (DESIGN.md: tab bar, compact top bar and phase strip, one-tap New entry), light and dark mode.
- **M** Basic accessibility: keyboard reachable controls, labels on inputs, visible focus, sufficient contrast.
- **M** Tests: permission checks for every write view, audit written for every change (asserted as the events the action added, never by emptying the trail: D38), Turkish fold function, import idempotency, mass budget arithmetic, test-analysis statistics.
- **M** `python manage.py check --deploy` clean when `DEBUG=False` settings are used (secure cookies, HSTS configurable, allowed hosts from env).
- **S** Backup: management command `backup` that copies the SQLite file (using SQLite's backup API) and media into a dated, verified archive, and `restore_backup` that unpacks one into an empty folder.
- **W** Real-time multi-user editing, notifications, mobile app.

## 12. Milestones (build in this order)

1. **Skeleton.** Django project, settings from env, `.gitignore`, `requirements.txt`, ruff, pytest, base template with the prototype's CSS tokens, English navigation (Architecture · Project log · Test analysis · Inventory · Glossary · Activity). README with run steps.
2. **Users and audit.** Custom user model (first/last name required) created **before the first migration**; registration with admin approval; roles; `AuditEvent` and the audit service helper; Activity page. Tests.
3. **Model import and architecture page.** Model tables, `import_model`, architecture page reusing the prototype JS/CSS, progress rail with tick/untick + reason; ownership, node progress, the Everyone / Me / subteam filter and the ICD Owner column (§4.1). Tests.

**3b. Rules.** *(Done 2026-12-29, pending Tunay's review in the browser.)* Rulebook versions, rules as data with outcome categories, compliance, automatic checks and violation alerts (banner, status lights), version diff (§10b). Tests.

**3c. Score.** *(Done 2026-12-30, pending Tunay's review in the browser; the generator is postponed, D79.)* Our values, base values (presets, manual), flight simulation, saved scenarios, improvement advice (§10c). Tests.

4. **Project log and test analysis.** *(Done 2026-12-08, pending Tunay's review in the browser.)* First, before the log forms: a form that fails after a redirect shows its message next to that form, where the page lands, not only at the top of the page (found in the Milestone 3 design QA; WCAG 3.3.1). Then `import_seed` for the prototype's log, checks and inventory; log CRUD, filters, search, language tag; analysis page. Tests.
5. **Inventory and images.** *(Done 2026-12-28, pending Tunay's review in the browser.)* Part types (with "in use"), units (with location/status), specs, mass budget over on-aircraft units, component list with CSV, image pipeline, PA links, TPM current value. Tests.
6. **Export and backup.** *(Done 2026-12-30, pending Tunay's review in the browser. The real `uav-team-log` repository is created when the team starts using the site; the analyses' part of the export comes with Milestone 8.)* `export_log`, CSV exports, `backup`. Tests.
7. **Preparing for the server.** Split in two (PO decision 2026-12-30, `docs/plans/milestone-7.md`): **7a, the demo** (done 2026-12-30): `SITE_ENV`, the error pages, and a script and page to show the site to the team from a copy of the data. **7b, the handover** (done on our side 2026-12-31, D97; D99 to D109; the trial on the server is next): two teammates deploy and run the site with `docs/DEPLOY.md`; this milestone prepares everything and **deploys nothing**. Production settings that refuse to start when they are unsafe, `check --deploy` clean, the visitor's real address from one trusted header, 60 writes a minute per user. PostgreSQL with two users: the app's own gets no UPDATE/DELETE privilege on the audit table (D17). `backup` and `restore_backup` for PostgreSQL, `move_database`, an encrypted copy that opens on a laptop with SQLite. The guide's commands are rehearsed on a fresh Linux machine (`.github/workflows/rehearsal.yml`). The rehearsal has passed and the first version is v1.0.0 (`docs/RELEASES.md`). Next, and not by us: the trial on the server with an empty database, then the move of the real data.
8. **Analyses and simulations.** Records, private large files, polar plots and overlays, export rules (§10d). Tests.

Each milestone is done when: tests pass, ruff is clean, the app runs, README is current, and Tunay has seen it in the browser.

## 13. Out of scope for now

Flight-data (ArduPilot `.bin`) analysis, CAD viewers, chat, notifications by email or push (in-app alerts, §10b, are in scope), any public page, any connection to the aircraft.
