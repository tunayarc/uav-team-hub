# UAV Team Hub

Private web app for the METU NCC IEEE TEKNOFEST fixed-wing UAV team: system architecture (Arcadia OA/SA/LA/PA), progress rail, project log, test analysis, inventory and audit trail.

- `SPEC.md`: what we are building (requirements, priorities, milestones).
- `CLAUDE.md`: how the code is written (stack, rules, workflow).
- `docs/DECISIONS.md`: short records of non-obvious decisions.
- `docs/prototype/index.html`: the single-page prototype; open it in a browser.
- `data/model.json`, `data/seed_state.json`: architecture model and starting data exported from the prototype.

## Status

Milestone 1 (skeleton) is done: the site runs and shows the navigation with placeholder pages. There are no accounts yet (Milestone 2), so **do not run `migrate` yet**. If you already did, delete `var/db.sqlite3`.

## Run it locally

Needs Python 3.14. On Windows the `py` launcher picks the right one; the plain `python` on the PATH may be a different interpreter.

Windows (PowerShell):

```powershell
py -3.14 -m venv .venv
.venv\Scripts\Activate.ps1
$env:PYTHONUTF8 = "1"
pip install -r requirements.txt
copy .env.example .env
python manage.py runserver
```

macOS / Linux:

```bash
python3.14 -m venv .venv
source .venv/bin/activate
export PYTHONUTF8=1
pip install -r requirements.txt
cp .env.example .env
python manage.py runserver
```

Then open http://127.0.0.1:8000/.

Edit `.env` before running: set `SECRET_KEY` to a random string. This command prints one:

```bash
python -c "from django.core.management.utils import get_random_secret_key as k; print(k())"
```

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
- `templates/`: site-wide templates (`base.html`).
- `static/css/hub.css`: the prototype's stylesheet, extracted unchanged. `static/css/site.css`: additions for the web app.
- `var/`: local runtime data (database, uploads), not in git.
