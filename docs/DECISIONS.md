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

- **Decision:** log author FK may be empty; `author_label` keeps the seed's text ("Claude (from chat)"). Imported ticks have no person and are stamped 12:00 Istanbul time on their date.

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
