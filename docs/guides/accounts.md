# Accounts and roles

- **First admin:** `python manage.py createsuperuser`. It asks for an `@metu.edu.tr` email, first and last name, department code (e.g. `EEE`) and a password of at least 10 characters. This account is approved, has the `admin` role and can sign in straight away.
- **Everyone else signs up** at `/accounts/signup/` (an `@metu.edu.tr` address), or with Google once `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` are set in `.env`. A password sign-up must click the verification link from the email; locally the email, with its link, is printed in the terminal running the server.
- **New accounts wait for approval.** An admin opens **Team** (left rail, or More on a phone), picks the role and clicks **Approve**. Role changes, deactivation and reactivation need a reason; every change appears on the **Activity** page.
- **Roles:** `viewer` reads everything; `member` also edits; `admin` also manages accounts, the calendar, the rulebook and the numbers behind the score.
- **Department and subteam lists** are `TEAM_DEPARTMENTS` and `TEAM_SUBTEAMS` in `config/settings.py`. Add entries there; no migration is needed. Never change or remove a code that is in use.
- **Promote an existing account** to superuser admin (approved, role admin, email verified; audited): `python manage.py promote_admin <email> --reason "..."`.
- **Django admin** (`/admin/`, or `ADMIN_URL`) is for superusers only and is read-only for users and audit events.
- **Light or dark:** the site follows the device until you pick one in the account menu (top right; More on a phone).
