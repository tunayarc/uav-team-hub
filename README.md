# UAV Team Hub

A private site for our 10-person team at METU NCC, which builds a fixed-wing UAV for the TEKNOFEST International UAV Competition. It is the one place for our design, our work and our evidence: what we decided, what we tested, and what is left to do. Only people whom an admin has approved can see it.

![The Architecture page: the menu, the countdowns and the V-model with its four layers](docs/images/architecture.webp)
*The people in this picture are invented.*

## What it does

- **Architecture:** the system model in four layers (needs, functions, logical and physical parts), who owns what, and the progress steps.
- **Project log:** what we did, decided and tested, with photos.
- **Test analysis:** how often each capability worked, and which ones count as verified.
- **Inventory:** parts, where each one is, datasheets, and the take-off mass.
- **Rules:** the competition rules, checked against our data. A broken rule shows on every page.
- **Score:** how many points we would get, and what gains the most.
- **Calendar:** competition dates and our own milestones, with countdowns.
- **Team:** who is in the team, sign-ups that wait for approval, and roles.
- **Activity:** who changed what, when and why.
- **Glossary:** the terms and abbreviations we use.

The search box at the top finds people, log entries, parts, requirements and parts of the model.

## Where to go

| I want to… | Read this |
|---|---|
| try the site on my laptop | [Run it on your computer](#run-it-on-your-computer) |
| get the newest version | [Update your copy](#update-your-copy) |
| put it on a server | [`docs/DEPLOY.md`](docs/DEPLOY.md) |
| know what a version changes | [`docs/RELEASES.md`](docs/RELEASES.md) |
| show it to the team | [`docs/DEMO.md`](docs/DEMO.md) |
| use or look after one part: rules, score, backups, accounts… | [`docs/guides/`](docs/guides/README.md) |
| change the code | [Work on the code](#work-on-the-code) |

## Run it on your computer

You need git and Python 3.14 (our tests also pass on 3.12). On Windows use PowerShell, and `py -3.14` as below: plain `python` may be another version.

1. **Get the code.** The repository may be private: if you cannot clone it, ask Tunay for access on GitHub. The filter leaves out old versions of our test images: about 100 MB instead of 400. If the download breaks off, delete the new folder and clone again.
   ```bash
   git clone --filter=blob:none https://github.com/tunayarc/uav-team-hub.git
   cd uav-team-hub
   ```
2. **Make a virtual environment and switch it on.** The last two lines are needed again in every new terminal; the last one keeps Turkish letters right.

   Windows:
   ```powershell
   py -3.14 -m venv .venv
   .venv\Scripts\Activate.ps1
   $env:PYTHONUTF8 = "1"
   ```
   If Windows says that running scripts is disabled, run `Set-ExecutionPolicy -Scope Process RemoteSigned` and repeat the second line.

   macOS or Linux:
   ```bash
   python3.14 -m venv .venv
   source .venv/bin/activate
   export PYTHONUTF8=1
   ```
3. **Install the packages and copy the settings.**
   ```bash
   pip install -r requirements-dev.txt
   cp .env.example .env
   ```
4. **Set your `SECRET_KEY`.** This prints a new one. Open `.env` and put it after `SECRET_KEY=`, in place of the example. Never share `.env` and never commit it.
   ```bash
   python -c "import secrets; print(secrets.token_urlsafe(50))"
   ```
5. **Make the database and load the starting data.**
   ```bash
   python manage.py migrate
   python manage.py createcachetable
   python manage.py import_model data/model.json
   python manage.py import_seed data/seed_state.json
   ```
6. **Make the first admin account:** `python manage.py createsuperuser`. It asks for an `@metu.edu.tr` address, your name, your department code (such as `EEE`) and a password.
7. **Load the competition rules,** with the address you just entered:
   ```bash
   python manage.py import_rules data/rules/2026-v7.json --actor you@metu.edu.tr
   ```
8. **Start the site:** `python manage.py runserver`. Sign in at <http://127.0.0.1:8000/>. Ctrl+C stops it.
9. **Switch the rules on,** in the browser: Rules → Rulebook versions → 2026 V7 → Activate….

**How a new user gets in:** they sign up with an `@metu.edu.tr` address and open the link in the mail to confirm it. On your computer that mail appears in the terminal. Then an admin opens Team, picks a role and clicks Approve.

**If it does not start,** read the last line: it names the setting. `.env` must hold `SITE_ENV=local`, as the example does; `ALLOWED_HOSTS` may then name only this computer and private network addresses. [`.env.example`](.env.example) explains every setting.

## Update your copy

Your data and your `.env` stay. Stop the site with Ctrl+C. In the project folder, with the virtual environment on (step 2 above):

```bash
python manage.py backup
git pull
pip install -r requirements-dev.txt
python manage.py migrate
python manage.py createcachetable
python manage.py check
python manage.py runserver
```

**If `git pull` refuses because of local changes, do not force it.** Save them with `git stash push --include-untracked`, and ask Tunay before you go on. Your changes are then kept inside git, not lost.

## Put it on a server

Follow [`docs/DEPLOY.md`](docs/DEPLOY.md). **Install a version tag, never `main`.** [`docs/RELEASES.md`](docs/RELEASES.md) lists the versions and what each update needs.

We assume four things. If one is wrong, tell Tunay first, and we change that part:

1. **Does the site get a host name of its own,** like `uav.example.org`, not a path like `example.org/uav`? *We assume its own.*
2. **Does it run directly on Linux, or in containers?** *We assume directly.*
3. **Can we have PostgreSQL 14 or newer, with two database users of our own? Which version is it?** *We assume yes.*
4. **Does your mail service accept SMTP?** *We assume yes.*

## Work on the code

Run these five checks before every commit. The last one needs `python -m playwright install chromium` once.

```bash
ruff check .
ruff format --check .
pytest
python manage.py check
pytest visual
```

- [`SPEC.md`](SPEC.md): what we build. [`CLAUDE.md`](CLAUDE.md): how we write code, and every command.
- [`docs/DESIGN.md`](docs/DESIGN.md): how every page looks and behaves.
- [`docs/DECISIONS.md`](docs/DECISIONS.md): why things are the way they are.
- [Tests](docs/guides/tests.md) and [code layout](docs/guides/code-layout.md): the page snapshots, PostgreSQL, and what is where.

## Status

- **Done:** every page above, backups, the export for the paper, and the guide for the server.
- **For a server:** install v1.0.1. The guide has passed a rehearsal on a fresh Linux machine.
- **Next:** a trial on the real server with an empty database, then our real data.
- **Later:** a page for design analyses, such as wing profiles and structural calculations, with their files and graphs.
