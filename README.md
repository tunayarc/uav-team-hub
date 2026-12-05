# UAV Team Hub

Private web app for the METU NCC IEEE TEKNOFEST fixed-wing UAV team: system architecture (Arcadia OA/SA/LA/PA), progress rail, project log, test analysis, inventory and audit trail.

- `SPEC.md`: what we are building (requirements, priorities, milestones).
- `CLAUDE.md`: how the code is written (stack, rules, workflow).
- `docs/DECISIONS.md`: short records of non-obvious decisions.
- `docs/prototype/index.html`: the single-page prototype; open it in a browser.
- `data/model.json`, `data/seed_state.json`: architecture model and starting data exported from the prototype.

## Status

- Milestone 1 (skeleton): done.
- Milestone 2 (users and audit): sign-up and sign-in (email + password for @metu.edu.tr addresses, or Google), admin approval, roles, the Team page and the Activity page. The other sections are still placeholders.

## Run it locally

Needs Python 3.14. On Windows the `py` launcher picks the right one; the plain `python` on the PATH may be a different interpreter.

Windows (PowerShell):

```powershell
py -3.14 -m venv .venv
.venv\Scripts\Activate.ps1
$env:PYTHONUTF8 = "1"
pip install -r requirements.txt
copy .env.example .env
python manage.py migrate
python manage.py createcachetable
python manage.py createsuperuser
python manage.py runserver
```

macOS / Linux:

```bash
python3.14 -m venv .venv
source .venv/bin/activate
export PYTHONUTF8=1
pip install -r requirements.txt
cp .env.example .env
python manage.py migrate
python manage.py createcachetable
python manage.py createsuperuser
python manage.py runserver
```

Then open http://127.0.0.1:8000/.

Edit `.env` before running: set `SECRET_KEY` to a random string. This command prints one:

```bash
python -c "from django.core.management.utils import get_random_secret_key as k; print(k())"
```

## Accounts

- **First admin:** `python manage.py createsuperuser`. It asks for an `@metu.edu.tr` email, first and last name, department code (e.g. `EEE`) and a password of at least 10 characters. This account is approved, has the `admin` role and can sign in straight away.
- **Everyone else signs up** at `/accounts/signup/` (an `@metu.edu.tr` address), or with Google once `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` are set in `.env`. A password sign-up must click the verification link from the email; locally the email, with its link, is printed in the terminal running the server.
- **New accounts wait for approval.** An admin opens **Team** (top right), picks the role and clicks **Approve**. Role changes, deactivation and reactivation need a reason; every change appears on the **Activity** page.
- **Roles:** `viewer` reads everything; `member` also edits (from Milestone 3 on); `admin` also manages accounts.
- **Department and subteam lists** are `TEAM_DEPARTMENTS` and `TEAM_SUBTEAMS` in `config/settings.py`. Add entries there; no migration is needed. Never change or remove a code that is in use.
- **Promote an existing account** to superuser admin (approved, role admin, email verified; audited): `python manage.py promote_admin <email> --reason "..."`.
- **Django admin** (`/admin/`, or `ADMIN_URL`) is for superusers only and is read-only for users and audit events.

`PYTHONUTF8=1` makes Python read and write UTF-8 (Turkish text) whatever the Windows code page is. Set it in every terminal you use for this project.

## Checks (run before every commit)

```bash
ruff check .
ruff format --check .
pytest
python manage.py check
```

## Layout

- `config/`: Django settings and root URLs. Settings come from environment variables or `.env`. Tests use `config/test_settings.py`.
- `core/`: base pages and navigation.
- `accounts/`: the user model, sign-up rules (allauth adapter, forms, approval stage), the Team page and its services.
- `audit/`: the append-only `AuditEvent`, `audit.services.record()` and the Activity page.
- `templates/`: site-wide templates (`base.html`).
- `static/css/hub.css`: the prototype's stylesheet, extracted unchanged. `static/css/site.css`: additions for the web app.
- `var/`: local runtime data (database, uploads), not in git.
