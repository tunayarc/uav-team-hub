# UAV Team Hub — instructions for Claude Code

Read this file and `SPEC.md` at the start of every session. `SPEC.md` says **what** to build; this file says **how** to work.

## What this project is

A private web app for a 10-person university team (IEEE student branch, METU NCC) building a fixed-wing UAV for the TEKNOFEST International UAV Competition. It replaces Capella and spreadsheets as the team's single shared tool: system architecture (Arcadia layers OA/SA/LA/PA), progress rail, project log, test analysis, inventory, glossary.

The working prototype is `docs/prototype/index.html` (a single HTML page). Open it in a browser to see the expected behaviour; the look is now set by `docs/DESIGN.md`. Its data is exported in `data/model.json` and `data/seed_state.json`.

It runs **locally first** (one developer laptop). Later it moves to an IEEE branch server (probably a Linux VPS). Write nothing that only works on one machine.

## Project principle (from the team; do not violate)

- Treat this as a professional engineering project, not a student exercise. The end product of the UAV project is a reproducible engineering paper; this app is where its raw material lives.
- **Use proven, boring, off-the-shelf solutions.** Do not hand-roll what a mature library or the framework already does (auth, sessions, password hashing, CSRF, admin, migrations, image processing, markdown, date handling).
- Custom code only where it adds value: the domain model, the architecture diagram, the analysis views, the import/export.

## The person you work with

Tunay (EEE student) is the product owner. He gives ideas and decisions; you write all the code. He reads Turkish and English; talk to him in English, keep code, comments, commits and UI in English.

- Ask before: adding a dependency, changing the data model in a way that needs a data migration on existing data, deleting data, or anything that touches GitHub remotes.
- Do not ask about things the spec or this file already decides.

## Stack (decided)

- Python 3.12+, **Django 5.x**, **SQLite** locally (keep it PostgreSQL-compatible: no SQLite-only SQL).
- Server-rendered Django templates. Small vanilla JS only where interaction needs it (the architecture diagram, filters). **No** React/Vue/SPA, no Node build step, no CSS framework that needs a build. Plain CSS on the design tokens of `docs/DESIGN.md`.
- **Pillow** for images. **pytest + pytest-django** for tests. **ruff** for lint/format.
- Dependencies pinned in `requirements.txt` (what a server needs) and `requirements-dev.txt` (tests, ruff). Settings from environment variables (`django-environ` or plain `os.environ`), with a `.env.example`; never commit secrets.
- Static files served by Django in dev; `whitenoise` acceptable for production later.

## Rules for the code

1. **UI is English.** Every label, button, enum display name, analysis text. Users may write free-text fields (log text, notes) in Turkish; that is data, not UI.
2. **Choice fields are stored as language-neutral codes** (`test`, `decision`, …), with English display labels.
3. **Every state change writes an audit event** (who, server time, action, target, old → new, reason). Audit events are append-only: no update or delete path, not even in the admin, and not in tests either: a test asserts the events its action added (the `new_events` fixture), never an empty trail (D38).
4. **Nothing is hard-deleted from the UI.** Use soft delete (`deleted_at`, `deleted_by`, `delete_reason`). Admin superusers may hard-delete only through a management command that also writes an audit event.
5. **Authorization on the server**, never only by hiding buttons. Every view that changes data requires login and the right role; write a test for each.
6. **Turkish-aware search:** search compares folded text (İ/I/ı → i, then ç ğ ö ş ü → c g o s u, lowercase). Implement once in a utility, store a folded search column, test it.
7. **Uploaded images:** re-encode with Pillow (strips EXIF/GPS), max 1600 px long side, JPEG/WebP, size limit; validate the type by content, not by extension.
8. **Migrations are part of the change.** Never edit an applied migration. Keep `data/model.json` import idempotent.
9. Times stored in UTC, shown in the team's local time: Northern Cyprus, `Asia/Famagusta` (UTC+2 in winter, UTC+3 in summer). Official TEKNOFEST times of day are Turkish time (`Europe/Istanbul`) and are shown in both zones when they differ (D35).
10. Keep views thin: domain logic in `services.py` / model methods, so it is testable without HTTP.
11. **Every page follows `docs/DESIGN.md`**: its tokens (never raw colours or font families in CSS or templates; type sizes and spacing from the token scales where one fits), its components, its layout on desktop and phone, its colour families and its UX, copy and motion rules. Work through its checklist (§9) for every new or changed page, and check screenshots at 1440 px and 390 px in light and dark before committing. A new component or token goes into DESIGN.md in the same commit; `static/css/tokens.css` is generated by `docs/design/tokens.py`, never edited by hand.

## Design QA loop (required for every page you build or change)

Run it after the page works and its tests pass, before committing. `docs/DESIGN.md` and its tokens are the only design authority: a tool's advice that contradicts them is a finding to report, not a change to make. `PRODUCT.md` gives the tools the product context.

1. **Screenshots** (webapp-testing skill): the page at 390 and 1440 px, light and dark, with realistic data. Look at every one.
2. **Critique, then audit:** `/design:design-critique` on the screenshots, then `/impeccable audit` on the page. Fix every P0 and P1 finding. Then `/impeccable polish`; if the page feels busy, `/impeccable quieter` or `/impeccable distill` instead.
   - Never use Impeccable's `bolder`, `overdrive` or `delight`, and never its `document`, `extract` or `live`: they would create a second design system or redesign the look.
   - Its hook stays off (`/impeccable hooks off`). Run its detector by hand: `impeccable detect --json --changed`.
3. **Chrome DevTools MCP** on the running dev server:
   - `lighthouse_audit` on mobile: accessibility and best practices.
   - A performance trace: report LCP; CLS must be 0.
   - The network transfer sizes, against the 100 KB budget (`docs/DESIGN.md` §10).
4. **Guidelines and accessibility:** the web-design-guidelines skill on the changed templates and CSS, then `/design:accessibility-review`.
5. **Baselines:** run `pytest visual`. Update the snapshot baselines (`pytest visual --update-snapshots`) only when the change is intended, and look at every updated image before committing it.

At the end of each task, report a short summary (at most 10 bullets; the full findings go in `docs/design/qa/`): what you fixed, what you left open, and why.

## How to work

- **Usage budget (Tunay, 2026-12-07):**
  - For small fixes run only ruff, pytest, the affected snapshot tests and the guidelines check. Run the full design QA loop (critique, Impeccable, Lighthouse) once at the end of each milestone, or when a new page is added.
  - End-of-task reports: at most 10 bullet points; details go in files under `docs/`.
- Work in small, verifiable steps from the milestone list in `SPEC.md`. One milestone at a time; finish with tests passing and the app running.
- Before writing a feature, state in 2–4 lines what you will change and how you will check it.
- After each step: run `ruff check`, `ruff format --check`, `pytest`, `pytest visual` and `python manage.py check` (for a small fix, only the affected snapshot tests: see the usage budget above). Fix failures before moving on. Do not claim something works without running it.
- Commit after each completed step with a clear message (imperative mood, what and why). Do not push unless Tunay asks.
- Update `README.md` (what it is, how to run it), the guide of the part you changed (`docs/guides/`) and `docs/DECISIONS.md` (short ADR-style entries: decision, why, alternatives rejected) when you make a non-obvious choice.
- If the spec is ambiguous or contradicts itself, stop and ask with a concrete proposal, rather than guessing silently.
- Whenever you are stuck, unsure, or about to make a choice the spec does not settle, stop and ask Tunay with a concrete proposal (use multiple-choice questions when possible). Do not guess silently.

## Commands (keep this section current)

Python: the venv is built with Python 3.14. On Windows create it with `py -3.14 -m venv .venv` (the plain `python` on the PATH may be another interpreter, e.g. MSYS2's, which cannot install Pillow wheels). Set `PYTHONUTF8=1` in the environment for every script and command you run, so Python reads and writes UTF-8 (Turkish text) regardless of the Windows code page.

```bash
py -3.14 -m venv .venv                       # macOS/Linux: python3.14 -m venv .venv
source .venv/bin/activate                    # Windows PowerShell: .venv\Scripts\Activate.ps1 ; Git Bash: source .venv/Scripts/activate
export PYTHONUTF8=1                          # PowerShell: $env:PYTHONUTF8 = "1"
pip install -r requirements-dev.txt          # everything for development; a server installs requirements.txt only
python -m playwright install chromium        # once, for `pytest visual`
cp .env.example .env                         # then set SECRET_KEY in .env; SITE_ENV=local is required
python manage.py migrate
python manage.py createcachetable             # rate-limit counters (database cache); idempotent
python manage.py import_model data/model.json
python manage.py import_seed data/seed_state.json
python manage.py import_rules data/rules/2026-v7.json --actor <admin email>   # after createsuperuser; a draft, --dry-run to preview
python manage.py check_rules                  # run every rule check again, e.g. after a restore
python manage.py createsuperuser
python manage.py runserver
python manage.py backup                      # database and uploads into one verified archive (var/backups)
python manage.py restore_backup <zip> --to <empty folder>   # never over the live data; steps in docs/guides/backup-and-restore.md
python manage.py restore_backup <zip> --to <empty folder> --database <empty database>   # an archive from PostgreSQL
python manage.py move_database --from <SQLite file> | --to <new SQLite file>   # DATABASE_URL names PostgreSQL; as the owner
python manage.py export_log <clone> [--init] [--commit] [--push]   # the mirror for the paper; never this repository
powershell -File tools/demo.ps1 [-LaptopOnly] [-Clean]   # the demo, on a copy (docs/DEMO.md)
pytest
python tools/postgres_tests.py --bin <PostgreSQL's bin folder>   # the tests on PostgreSQL as a server's two users (docs/guides/tests.md)
git push origin main:rehearsal                # only when Tunay asks: rehearses docs/DEPLOY.md on a fresh Linux machine of GitHub (D106)
pytest visual                                # every page at 390/1440 px, light/dark, against the baselines
pytest visual --update-snapshots             # only for an intended change; review every image
python docs/design/tokens.py                # only after changing a theme: regenerates static/css/tokens.css and static/img/favicon.svg
```
