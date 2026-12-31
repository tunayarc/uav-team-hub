# Milestone 7: security review of the plan, 2026-12-30

> Written for a server of our own. Since 2026-12-31 the team leader deploys the site himself (D99); `milestone-7.md`, section “Security”, says which findings changed.

By the security-reviewer agent, on the first draft and the code. 20 findings; each was checked before it went into the plan. This file also keeps the details that are too fine for the plan.

## Taken

1. **Must. The start-up check blocked the owner's own commands.** Settings are checked on import, for every command. The database rights are checked in `config/wsgi.py`, which only a web server loads, and by `db_privileges --check` before each start. Who runs what: `uavhub_owner` runs `migrate`, `createcachetable`, `db_privileges`, `move_database` and restores; `uavhub_backup` runs `backup`; `uavhub` runs everything else, `check_rules` too, because it writes audit events. Not in `AppConfig.ready()`, as the review proposed: Django advises against queries there.
2. **Must. The demo copy kept real passwords, on an unencrypted connection.** Real accounts get unusable passwords, sessions are emptied, and Tunay signs in with a demo admin too. The command that does it refuses a database outside the demo folder.
3. **Uploads were read before the limit.** The limiter is a middleware after sign-in, before Django reads the body. nginx: 1 MB by default, 41 MB for the four upload addresses.
4. **300 cache rows.** Confirmed in Django's code: the surplus goes by key, not by age. `MAX_ENTRIES` 100,000.
5. **https behind the proxy.** nginx sets `X-Forwarded-Proto`, `X-Forwarded-For` and `X-Real-IP` itself; `SECURE_PROXY_SSL_HEADER` and `SECURE_SSL_REDIRECT` in production.
6. **`.env` and `var/`.** `SITE_ENV=production` counts only from the process environment. `VAR_DIR` becomes a setting, and production creates no folder in the code.
7. **The update script as root.** Root only fetches and installs, prebuilt packages only. Every `manage.py` runs as a service user. The server gets a read-only deploy key.
8. **PostgreSQL's log.** `log_error_verbosity = terse`, `log_min_error_statement = panic`; the rehearsal provokes a duplicate e-mail and searches the log.
9. **Links that are secrets.** allauth puts reset and confirmation keys in the path. nginx writes a placeholder; gunicorn's access log stays off; link tracking at the mail service is off.
10. **Copies left behind.** A date for deleting the SQLite files; the rehearsal machine is removed with its data; a mail catcher there.
11. **Restore.** Only as `uavhub_owner`, with `--no-owner --no-privileges --single-transaction --exit-on-error`. Only our own archives: a dump can run SQL.
12. **B2.** Confirmed at the source: a key that can only upload can still hide files. So Object Lock, an EU region, and a rule that removes copies after 6 months.
13. **Bundled libraries.** Pillow and psycopg bring their own; the monthly list has `pip list --outdated`.
14. **Rights in detail.** The table name comes from the model. No default privileges. The backup user gets `pg_read_all_data`. No superuser, CREATEDB, CREATEROLE, BYPASSRLS, membership or CREATE for `uavhub`; `REVOKE CONNECT FROM PUBLIC`; `listen_addresses = ''`; only `peer` in `pg_hba.conf`. `uavhub` keeps full rights on the session and cache tables.
15. **Id counters after the move**, with a test; the command is called `move_database`, because `core/backup.py` has a `copy_database` already.
16. **CSP.** `style-src-attr 'unsafe-inline'` only; `frame-ancestors`, `base-uri`, `object-src`; a header that is already set, as on PDFs, stays; the hash is tested on the rendered page.
17. **The address.** `ALLAUTH_TRUSTED_CLIENT_IP_HEADER`, used by the audit trail too; socket mode 0660; IPv6 limited per /64.
18. **Backup contents.** Session and cache rows left out; the B2 key readable only by `uavhub_backup`; mail and Google secrets only by the site; the code version from a file when git is not there.
19. **The demo script.** `runserver --insecure --noreload` (static files without `DEBUG`), uploads inside the temporary folder, the rule limited to `192.168.137.0/24`, no fallback to all addresses, leftovers removed at each start.
20. **systemd and nginx.** `ProtectSystem=strict`, `PrivateTmp`, `NoNewPrivileges`; unknown host names get no answer.

## Not taken, or not right

- **"No account with this address is not a setting":** it is, `ACCOUNT_EMAIL_UNKNOWN_ACCOUNTS` in the installed allauth.
- **"Parallel uploads are refused wrongly because of the lock":** the lock is held only while the counter is written, not during the upload.
- **Signed tags and package hashes:** more keys to keep than 8 people will look after. The update script shows the commit id, to compare with GitHub.
- **Invented data for the rehearsal:** the move must be proven on the real rows. They stay on this laptop.
