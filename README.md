# UAV Team Hub

Private web app for the METU NCC IEEE TEKNOFEST fixed-wing UAV team: system architecture (Arcadia OA/SA/LA/PA), progress rail, project log, test analysis, inventory and audit trail.

- `SPEC.md`: what we are building (requirements, priorities, milestones).
- `CLAUDE.md`: how the code is written (stack, rules, workflow).
- `docs/DECISIONS.md`: short records of non-obvious decisions.
- `docs/DESIGN.md`: the design system every page follows (tokens, components, layout, UX rules).
- `docs/prototype/index.html`: the single-page prototype; open it in a browser.
- `data/model.json`, `data/seed_state.json`: architecture model and starting data exported from the prototype.

## For the people who deploy the site

**This version is for your own computer only. Do not put it on a server yet:** the guide is [`docs/DEPLOY.md`](docs/DEPLOY.md), but its commands still have to pass a rehearsal on Linux. The first version for a server is the first one that [`docs/RELEASES.md`](docs/RELEASES.md) marks as released. Until then, run the site locally ([Run it locally](#run-it-locally)), look around, and read the guide.

Four questions decide how the guide and some of the code look. We go on with the assumptions; tell Tunay if one is wrong, and we change that part.

1. **Does the site get a host name of its own**, like `uav.example.org`, not a path like `example.org/uav`? *We assume its own.*
2. **Does it run directly on Linux, or in containers?** *We assume directly.*
3. **Can we have PostgreSQL 14 or newer, with two database users of our own? Which version is it?** *We assume yes.*
4. **Does your mail service accept SMTP?** *We assume yes.*

**You have cloned the site already, and there is a new version.** Your data stays. Stop the site (Ctrl+C), then in the project folder, with the virtual environment active and `PYTHONUTF8=1` set as in [Run it locally](#run-it-locally):

```bash
python manage.py backup                      # before anything changes; it goes to var/backups
git pull
pip install -r requirements-dev.txt          # not requirements.txt: that is now only what a server needs
python manage.py migrate
python manage.py createcachetable
python manage.py check
python manage.py runserver
```

Your `.env` needs no new line: every new setting has a default on your own computer. [`.env.example`](.env.example) lists them all.

## Status

- Milestone 1 (skeleton): done.
- Milestone 2 (users and audit): sign-up and sign-in (email + password for @metu.edu.tr addresses, or Google), admin approval, roles, the Team page and the Activity page.
- Design pass (before Milestone 3): the design system in `docs/DESIGN.md`; the Calendar page with the countdowns and phase bar; global search (people for now); light/dark per account. Then the minimal pass: rounder and quieter, the one-line phase bar, Activity as a day-grouped timeline with an address per event (`/activity/<id>/`), local time in Cyprus, and a performance budget checked by the tests.
- Milestone 3 (model and progress): the system model imported from `data/model.json`; the Architecture page (V-model, the four layers, the diagram, element details with traceability, owners on LA/PA elements and PA interfaces, the owner filter); the progress rail with ticks, unticks, added and deleted steps, every change audited; the Glossary. Search also finds model elements and requirements.
- Milestone 4 (log and tests): the Project log (entries, test results and measurements, filters, search, Turkish or English text) and the Test analysis page.
- Milestone 3b (rules): the 2026 rulebook (V7) as data on the Rules page, automatic checks, confirmations by members, the banner and status light on every page while a rule is broken, and rulebook versions that admins copy, edit, compare and activate.
- Milestone 5 (inventory and images): part types and their physical units, the take-off mass budget, the component list with CSV, photos on parts and log entries (location data removed), datasheet PDFs, and the inventory's parts and mass on the Architecture page.
- Milestone 7a (demo): `SITE_ENV`, the error pages, and `tools/demo.ps1` to show the site from a copy of the data ([`docs/DEMO.md`](docs/DEMO.md)). The server (7b) is in work: two teammates deploy the site, and we prepare the app for it (`docs/plans/milestone-7.md`).
- Milestone 6 (export and backup): `backup` and `restore_backup`, the export for the paper (`export_log`) with its choice per log entry, and the test results as CSV. The real export repository is created when the team starts using the site.
- Milestone 3c (score): the Score page (our total out of 110, what gains the most points, the breakdown), our estimates, saved scenarios, the score of every logged flight, Compare, and the base values of the other teams.

## Run it locally

Needs Python 3.14. On Windows the `py` launcher picks the right one; the plain `python` on the PATH may be a different interpreter.

Windows (PowerShell):

```powershell
py -3.14 -m venv .venv
.venv\Scripts\Activate.ps1
$env:PYTHONUTF8 = "1"
pip install -r requirements-dev.txt
copy .env.example .env
python manage.py migrate
python manage.py createcachetable
python manage.py import_model data/model.json
python manage.py import_seed data/seed_state.json
python manage.py createsuperuser
python manage.py import_rules data/rules/2026-v7.json --actor <the email you just entered>
python manage.py runserver
```

macOS / Linux:

```bash
python3.14 -m venv .venv
source .venv/bin/activate
export PYTHONUTF8=1
pip install -r requirements-dev.txt
cp .env.example .env
python manage.py migrate
python manage.py createcachetable
python manage.py import_model data/model.json
python manage.py import_seed data/seed_state.json
python manage.py createsuperuser
python manage.py import_rules data/rules/2026-v7.json --actor <the email you just entered>
python manage.py runserver
```

`.env` must hold `SITE_ENV=local`; the example has it. Without it nothing starts, and the error says which line to add. With `local`, `ALLOWED_HOSTS` may name only this computer and private network addresses.

Then open http://127.0.0.1:8000/. The rules are a draft until an admin activates them: see [The rulebook](#the-rulebook).

### Show it to the team

`.\tools\demo.ps1` (Windows) runs the site from a temporary copy of the data, for this laptop and, on its hotspot, for phones. Your database, uploads and `.env` are only read. `-LaptopOnly` skips the phones; `-Clean` removes everything a crashed demo left. What to show, and a checklist for phones: [`docs/DEMO.md`](docs/DEMO.md).

### The model and the starting progress

`import_model` loads the four layers, their elements, flows, requirements and glossary from `data/model.json`. Run it again whenever the file changes: it updates what changed, retires what left the file (nothing is deleted), keeps owners and ticks, and writes one audit event. With an unchanged file it prints "No changes." and writes nothing. `--actor you@metu.edu.tr` records an admin as the one who ran it; without it the event says "system".

`import_seed` ticks the steps that `data/seed_state.json` marks as done, once. It never unticks, so it is safe to run again ("Ticked 0").

`import_seed` also adds the seed's log entries (`l1`, `l2`, …) to the Project log. It only creates: an entry already there (edited or not) is never changed, so a second run prints "Log: added 0 entries; already there 7". The whole file is checked first; one bad entry writes nothing.

It also adds the seed's parts (`i1`, `i2`, …) and their units to the inventory, create-only in the same way: a part that is there already (edited, deleted, or added by hand under the same name) is left alone with its units. A wrong category, status, physical node or link writes nothing, from any part of the file.

### The rulebook

The rules are data: one version per rulebook, and exactly one version is active. The site checks the team's data against the active one. `/rules/` lists its rules, broken ones and elimination risks first. A rule's page shows the Turkish quote, what its checks found and the data behind it; members confirm there the rules that no check can read.

**Load the 2026 rules (once, by an admin)**

1. Import the model first (`import_model`): the rules refer to its requirements and capabilities.
2. See what would happen: `python manage.py import_rules data/rules/2026-v7.json --actor <admin email> --dry-run`
3. Run it again without `--dry-run`. It makes a draft: nothing is checked yet, and only admins see it.
4. In the browser: **Rules → Rulebook versions → 2026 V7 → Activate…**, write why, and confirm.

**Run every check again:** `python manage.py check_rules`. Saving parts, log entries and dates runs the checks by itself. Use the command after restoring a backup, or after an update that changes a check. It says what changed; without an active version it has nothing to check.

**Load the 2027 rulebook (or any new version)**

In the browser, when little changed:

1. **Rules → Rulebook versions → New version from 2026 V7.** Enter the year, the revision and the PDF's name. Choosing the PDF fills in its name and fingerprint (SHA-256); the file itself is not uploaded.
2. In the new draft, go through the PDF and edit, add or remove rules: quote, page, outcome, limits.
3. **Compare with 2026 V7** and read every difference.
4. **Activate…** It lists what gets weaker and which alerts close. The 2026 version is archived and stays readable. No confirmation carries over: members confirm again.

From a file, when much changed (the tests then check every quote against the PDF):

1. Put the PDF in `docs/rules/2027/` and make its text next to it: `pdftotext -enc UTF-8 -layout <file>.pdf`
2. Copy `data/rules/2026-v7.json` to `data/rules/2027-v1.json`. Change `year`, `revision`, `published_on` and `source` at its top, then the rules. A rule that is the same rule keeps its `code`.
3. `pytest rules/tests/test_rule_data.py` finds each quote on the page it cites.
4. `import_rules data/rules/2027-v1.json --actor <admin email> --dry-run`, then without `--dry-run`. Running it again updates the draft; an active or archived version is refused.
5. Compare and activate in the browser, as in steps 3 and 4 above.

A mistake in the **active** version is corrected on the rule's own page (**Correct this rule**, with a reason).

### Project log and test analysis

`/log/` lists entries by day with filters and search; **New entry** (`N`) takes a title and Save. A *test* entry also takes a result per capability and measurements. `/analysis/` computes attempts, success rate, the run of successes and the Verified badge from those results. Admins set the number of successes that count as verified, and the measurement types, on that page; both are audited.

### Score

`/score/` answers two questions: how many of the 110 points would we get, and what should we work on next? The formula compares us with the best of the other teams, which we do not know, so a **field** (weak, typical or strong) stands in for them. Every number says where it comes from: **data** (log or inventory), **estimate** (typed in by us) or **assumption** (about the others).

**Enter estimates** (members)

1. **Score → Enter estimates**, or open **Our values**.
2. Fill in what you can and leave the rest empty. Clear a field to take an estimate back.
3. **Save estimates.** Until every value is there, the total says "At least".

An estimate counts only while there is no data. To replace one with data, log a test with its measurements (setup time, box diameter and length, unloaded take-off mass, task times, drop errors), or put the two weighed payloads on the aircraft in **Inventory**.

**Read the advice**

1. Pick the field: **Weak**, **Typical** or **Strong**.
2. **What gains the most points** lists the best steps first: the gain, the step, and the formula before → after.
3. Each step is tried alone. A heavier or slower aircraft may change other items, which the formula does not know.
4. Do not trust a gain more than its numbers: the line below says whether ours and the others' are data, estimates or assumptions.

**Save a scenario** (members)

1. **Score → New scenario.** The form starts from today's values.
2. Change what you want to test, ours or the others', and press **Try**. Nothing is saved yet.
3. Give it a name and press **Save as scenario**. It never changes again; to vary it, open it and choose **Copy and change**.

**Compare flights**

1. Log the flight: a *test* entry marked **Flight**, with a Task 1 or Task 2 time and the results (figure-eight, take-off, landing, detection).
2. **Score → Compare flights and scenarios.** Each flight shows the points it would have earned. What was not logged is never counted as failed; the page says what it assumed.
3. Tick up to four flights and scenarios, choose the field under **Against**, and press **Compare**. All columns use that one field.
4. **Save as scenario** under a flight keeps it as it is today.

**The other teams' numbers:** **Score → The field**. Admins change them one at a time under **Sources, edit**, each with a source; use "calibrated" only for a published result or our own measurement.

Edit `.env` before running: set `SECRET_KEY` to a random string. This command prints one:

```bash
python -c "import secrets; print(secrets.token_urlsafe(50))"
```

### Uploaded files

Photos and datasheet PDFs are stored under `MEDIA_ROOT` with random names and have no public address: `/media/part/<id>/full|thumb/`, `/media/log/<id>/full|thumb/` and `/inventory/documents/<id>/` look the row up and need a signed-in, approved account. A PDF is always a download. A deleted photo or document is no longer served; its file stays.

```bash
python manage.py sweep_media           # report files no row names, and rows without a file
python manage.py sweep_media --delete  # remove the orphan files (audited; --actor names the admin)
```

Files younger than an hour are never treated as orphans, because an upload writes its files before its rows are saved. Run it only with the database and `MEDIA_ROOT` that belong together.

### Backups

```bash
python manage.py backup                      # into BACKUP_DIR, by default var/backups
python manage.py backup --to E:/uav-backups  # into another folder, e.g. an encrypted USB disk
```

It is safe while the site is running. One run writes one `uav-hub-<date and time in UTC>.zip` with the database, every uploaded file and a list of checksums. The archive gets its name only after it was read back and compared with that list; a run that fails leaves no archive and removes none. The newest 10 archives stay, and the newest of each of the last 6 months (`--keep`, `--keep-months`).

- **An archive holds personal data and password hashes, and it is not encrypted.** Never put one in git or in a shared folder.
- `var/backups` is on the same disk as the database. Copy archives to another, encrypted disk.
- `.env` is not in the archive. Keep a copy of it in a password manager.
- Do not run `sweep_media --delete` at the same time.

**Restore a backup**

1. Stop the site.
2. `python manage.py restore_backup <the .zip> --to <a new folder>`, e.g. `--to var/restored-2027-01-15`. It checks the archive and everything it unpacks, and refuses a folder that is not empty. The old data stays where it is.
3. Put the two lines it prints (`DATABASE_URL` and `MEDIA_ROOT`) into `.env`. Keep the old lines as comments: they are the way back.
4. `python manage.py migrate`, `python manage.py createcachetable`, `python manage.py check_rules`, then `python manage.py sweep_media`, which only reports: it should find no missing file.
5. Start the site, sign in, and look at the newest log entries and a photo. What was entered after the backup is not there.

**On PostgreSQL** (a server) the same two commands use `pg_dump` and `pg_restore`; `POSTGRESQL_BIN` names their folder if the PATH does not. The archive also holds an SQLite copy, so the same `restore_backup --to` opens it on a computer without PostgreSQL ([`docs/DEPLOY.md`](docs/DEPLOY.md), chapter 9).

- The user who makes the backups sets `COMMANDS_ONLY=True` and gets none of the site's secrets: `.env.example` says what is left.
- A restore needs a new, empty database (the end of `deploy/postgresql.sql`) and runs as the owner of the tables: `restore_backup <the .zip> --to <a new folder> --database <its name>`. Only restore archives this site made itself: a PostgreSQL archive can run SQL.

**Move between SQLite and PostgreSQL**

`move_database --from <file>` fills a PostgreSQL database that was only just migrated, and `move_database --to <new file>` writes it back into an SQLite file. `DATABASE_URL` names the PostgreSQL database, as the owner of its tables. Every value is compared, and any difference undoes the whole move. An archive from a laptop comes to a server with `restore_backup`, then `migrate`, `createcachetable`, `move_database --from`, `db_privileges` and `check_rules`.

On a new computer, set the project up first ([Run it locally](#run-it-locally)) as far as `.env`, with the old `.env` if you have it, then start at step 2. Try a restore once every few months: it changes nothing on the live site as long as `.env` stays the same.

### The export for the paper

`export_log` writes a readable copy of the project into its **own** git repository (`uav-team-log`): one Markdown file per log entry, its photos, and CSV tables of test results, inventory, components and progress. The site stays the source: nothing is ever read back.

**That repository is meant to become public one day, with its whole history.** So:

- An entry is exported only if its author, or an admin, ticked **Include in the export** on its form. It is off by default. The command says how many entries it left out.
- **Inventory, components and progress are always exported**, whatever is ticked: every part's name, manufacturer, unit counts and mass, and every step of the progress rail. Once the repository is public, **competitors can read them**, old versions too.
- No people's names, e-mails, notes, serial numbers or datasheets are exported. Names in a text and faces in a photo cannot be found by a program: check them before you tick the box.
- What was exported once stays in that repository's history, even if the entry is deleted here.
- Before it is made public, work through [`docs/GOING_PUBLIC.md`](docs/GOING_PUBLIC.md).

**Once, when the team starts using the site:**

1. On GitHub, make a new **private** repository `uav-team-log`. Add nothing to it: no README, no `.gitignore`, no licence. (A file made there is a commit under your own name and address.)
2. Clone it beside this folder, not inside it, and let the command mark it:

```bash
git clone https://github.com/<owner>/uav-team-log.git ../uav-team-log
python manage.py export_log ../uav-team-log --init     # marks the clone and writes the first files
```

3. Go on with "Every time". From then on only `export_log` writes to it: a commit made by hand would publish its author's address.

**Every time:**

```bash
python manage.py export_log ../uav-team-log                    # writes files, commits nothing
git -C ../uav-team-log add --intent-to-add .                   # so that the next line shows new files too
git -C ../uav-team-log diff                                    # read what would be published; open new photos in images/
python manage.py export_log ../uav-team-log --commit           # commits, under a neutral name
python manage.py export_log ../uav-team-log --commit --push    # and pushes; never by force
```

With unchanged data it changes nothing. It refuses this repository, any folder that is not its own clone, and a file somebody changed by hand. `--actor <admin email>` names you on the Activity page.

The CSV files use commas and UTF-8. If Excel puts a whole row into one column (Turkish settings), use **Data → From Text/CSV** instead of a double-click.

## Accounts

- **First admin:** `python manage.py createsuperuser`. It asks for an `@metu.edu.tr` email, first and last name, department code (e.g. `EEE`) and a password of at least 10 characters. This account is approved, has the `admin` role and can sign in straight away.
- **Everyone else signs up** at `/accounts/signup/` (an `@metu.edu.tr` address), or with Google once `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` are set in `.env`. A password sign-up must click the verification link from the email; locally the email, with its link, is printed in the terminal running the server.
- **New accounts wait for approval.** An admin opens **Team** (left rail, or More on a phone), picks the role and clicks **Approve**. Role changes, deactivation and reactivation need a reason; every change appears on the **Activity** page.
- **Roles:** `viewer` reads everything; `member` also edits (from Milestone 3 on); `admin` also manages accounts.
- **Department and subteam lists** are `TEAM_DEPARTMENTS` and `TEAM_SUBTEAMS` in `config/settings.py`. Add entries there; no migration is needed. Never change or remove a code that is in use.
- **Promote an existing account** to superuser admin (approved, role admin, email verified; audited): `python manage.py promote_admin <email> --reason "..."`.
- **Django admin** (`/admin/`, or `ADMIN_URL`) is for superusers only and is read-only for users and audit events.
- **Calendar:** `migrate` fills it with the competition's stages, estimated from the 2026 dates. Admins add team milestones and mark dates Official on the **Calendar** page; the countdowns and the phase bar follow. One team milestone can carry the mark "Technical inspection": the rule checks compare the aircraft with that day.
- **Light or dark:** the site follows the device until you pick one in the account menu (top right; More on a phone).

`PYTHONUTF8=1` makes Python read and write UTF-8 (Turkish text) whatever the Windows code page is. Set it in every terminal you use for this project.

## Checks (run before every commit)

```bash
ruff check .
ruff format --check .
pytest
python manage.py check
pytest visual        # page screenshots against the baselines (needs Chromium, see below)
```

### The tests on PostgreSQL

A server runs PostgreSQL with two database users: one owns the tables, the other runs the site and can only read and add audit events. `tools/postgres_tests.py` runs the same tests that way, on a PostgreSQL of its own that it starts in a temporary folder and removes again. Nothing is installed and `var/db.sqlite3` is not touched.

```bash
# --bin: the folder with initdb. On Windows, unpack the official zip version anywhere outside this repository.
python tools/postgres_tests.py --bin <...>/pgsql/bin
python tools/postgres_tests.py --bin <...>/pgsql/bin rules/tests   # a part of them
python tools/postgres_tests.py --bin <...>/pgsql/bin --keep        # only the server; Ctrl+C ends it
```

Run it after a new migration, a new app (its tables need a line in `core/privileges.py`) or raw SQL.

### Visual snapshot tests

`visual/` renders every page at 390 and 1440 px, in light and dark, with Chromium (Playwright) and compares it with the baseline images in `visual/__snapshots__/`. The clock is frozen (Saturday 5 December 2026, 20:33 in Cyprus), so the pages look the same on any day. Baselines are per platform (the file name ends in `win32`, `linux`, …), because fonts render differently.

```bash
python -m playwright install chromium     # once, about 150 MB, outside the project
pytest visual                             # a failure leaves actual/expected/diff images in visual/snapshot_failures/
pytest visual --update-snapshots          # only for an intended change: look at every image, then commit them
```

The plain `pytest` run does not include them (they run in their own session; see `visual/conftest.py`).

### Design tools

The design QA loop in `CLAUDE.md` uses Claude Code skills and plugins. Two skills are vendored in `.claude/skills/` (`web-design-guidelines` from vercel-labs/agent-skills, `webapp-testing` from anthropics/skills); `skills-lock.json` records their source commit and hash. To update them, run `npx skills update` and copy the result from `.agents/skills/` into `.claude/skills/` (`.agents/` is ignored). Impeccable's settings are in `.impeccable/config.json` (its hook is off) and its product context in `PRODUCT.md`; the design system itself is only `docs/DESIGN.md`.

## Layout

- `config/`: Django settings and root URLs. Settings come from environment variables or, on your own computer, `.env`; `requirements.txt` is what a server installs. `site_env.py` refuses unsafe settings, `web.py` what only the web process must check. Tests use `config/test_settings.py`.
- `core/`: base pages and navigation. `privileges.py`: what the site's database user may do; `limits.py`, `address.py`, `csp.py`, `logs.py`: what protects a server.
- `deploy/`: examples for the server; for now the SQL for the two database users.
- `accounts/`: the user model, sign-up rules (allauth adapter, forms, approval stage), the Team page and its services.
- `audit/`: the append-only `AuditEvent`, `audit.services.record()`, the timeline component (`timeline.py`, `_timeline.html`) and the Activity page.
- `deadlines/`: the calendar (`Deadline`), its services, the Calendar page and the countdown rules (`timeline.py`).
- `arch/`: the system model (layers, elements, flows, requirements, glossary), `import_model` (`importer.py`), the owner services, and the Architecture and Glossary pages (`page.py` builds the page state).
- `rules/`: the rulebook as data (versions, rules, checks, confirmations, alerts) and `import_rules` (`importer.py`). `checks.py` holds the five check types, `services.py` runs them (`recheck`), raises and clears alerts and activates a version. `versions.py` copies, edits and corrects versions, `diff.py` compares two and lists what an activation changes. Its concurrency tests need PostgreSQL: they are skipped on SQLite.
- `score/`: the score. `formulas.py` is the rulebook's formula as pure functions, `values.py` reads our values, `advice.py` tries the steps, `flights.py` and `scenarios.py` score a flight or a scenario, `compare.py` puts them side by side. `rules` never imports it.
- `export/`: the export for the paper. `files.py` builds what leaves the app, `mirror.py` checks the clone, writes the difference, commits and pushes; `export_log` is the command. It has no tables.
- `progress/`: the progress rail (phases, steps, ticks), its services, `import_seed` (`seed.py`) and the rail's write views.
- `static/js/arch.js`: the layer diagram and the one-tap tick on the Architecture page only.
- `templates/`: site-wide templates: `base.html` and the shell parts (`_topbar`, `_phases`, `_rail`, `_tabbar`, `_titleblock`, `_icons`).
- `static/css/tokens.css`: design tokens, generated by `python docs/design/tokens.py` (do not edit by hand). `static/css/site.css`: the stylesheet, on those tokens only. `static/fonts/`: Archivo and Atkinson Hyperlegible Next (OFL).
- `docs/design/`: the design directions, the palette solver and the token generator.
- `visual/`: the Playwright snapshot tests and their baselines.
- `PRODUCT.md`: product context for design tools (points to `SPEC.md` and `docs/DESIGN.md`).
- `tools/demo.ps1`: the demo on a copy; `accounts/demo.py` takes the real passwords out of that copy and refuses any other database.
- `var/` (`VAR_DIR` moves it): local runtime data, not in git: the database, `var/media/` (uploaded photos; `MEDIA_ROOT` in `.env` moves it) and `var/tmp/` (large uploads while they arrive).
- `core/images.py`: the photo pipeline. Every upload is checked and re-encoded as WebP with no metadata (EXIF, GPS); the original is never kept.
- `core/backup.py`: `backup` and `restore_backup`. `core/csvfile.py`: every CSV file, with the formula guard.
- `core/dates.py`: how dates and times read (local time, Northern Cyprus: `Asia/Famagusta`).
- `docs/design/fonts.py`: cuts the font files to the weights in use (design-time tool, see DESIGN.md §10).
