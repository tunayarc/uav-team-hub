# UAV Team Hub

Private web app for the METU NCC IEEE TEKNOFEST fixed-wing UAV team: system architecture (Arcadia OA/SA/LA/PA), progress rail, project log, test analysis, inventory and audit trail.

- `SPEC.md`: what we are building (requirements, priorities, milestones).
- `CLAUDE.md`: how the code is written (stack, rules, workflow).
- `docs/DECISIONS.md`: short records of non-obvious decisions.
- `docs/DESIGN.md`: the design system every page follows (tokens, components, layout, UX rules).
- `docs/prototype/index.html`: the single-page prototype; open it in a browser.
- `data/model.json`, `data/seed_state.json`: architecture model and starting data exported from the prototype.

## For the people who deploy the site

**This version is for your own computer only. Do not put it on a server yet:** the guide is [`docs/DEPLOY.md`](docs/DEPLOY.md), but its commands still have to pass a rehearsal on Linux. The first version for a server is the first one that [`docs/RELEASES.md`](docs/RELEASES.md) marks as released. Until then, run the site locally ([Run it on your computer](#run-it-on-your-computer)), look around, and read the guide.

Four questions decide how the guide and some of the code look. We go on with the assumptions; tell Tunay if one is wrong, and we change that part.

1. **Does the site get a host name of its own**, like `uav.example.org`, not a path like `example.org/uav`? *We assume its own.*
2. **Does it run directly on Linux, or in containers?** *We assume directly.*
3. **Can we have PostgreSQL 14 or newer, with two database users of our own? Which version is it?** *We assume yes.*
4. **Does your mail service accept SMTP?** *We assume yes.*

**You have cloned the site already, and there is a new version.** Your data stays. Stop the site (Ctrl+C), then in the project folder, with the virtual environment active and `PYTHONUTF8=1` set as in [Run it on your computer](#run-it-on-your-computer):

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

## Run it on your computer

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

Then open http://127.0.0.1:8000/. The rules are a draft until an admin activates them: see [Rulebook](docs/guides/rulebook.md).

Edit `.env` before running: set `SECRET_KEY` to a random string. This command prints one:

```bash
python -c "import secrets; print(secrets.token_urlsafe(50))"
```

### Show it to the team

`.\tools\demo.ps1` (Windows) runs the site from a temporary copy of the data, for this laptop and, on its hotspot, for phones. Your database, uploads and `.env` are only read. `-LaptopOnly` skips the phones; `-Clean` removes everything a crashed demo left. What to show, and a checklist for phones: [`docs/DEMO.md`](docs/DEMO.md).

## Guides

How to use and look after each part of the site: [`docs/guides/`](docs/guides/README.md).

## Work on the code

Run these checks before every commit:

```bash
ruff check .
ruff format --check .
pytest
python manage.py check
pytest visual        # page screenshots against the baselines (needs Chromium, see docs/guides/tests.md)
```
