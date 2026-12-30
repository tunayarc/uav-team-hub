# Milestone 7: ready for a server, nothing deployed (SPEC §12)

Status: **approved by Tunay, 2026-12-30, and split.** 7a (commits 1 and 2: the demo) now; 7b (commits 3 to 9: the server) only after the team has seen the site and agrees. Security review folded in: `milestone-7-review.md`. Prices read on 2026-12-30.

**Suggested order:** the demo first (commits 1 and 2), because the team decides after it. The rest does not hold it up.

## What earlier decisions ask of this milestone

- **D17:** the app's database user cannot change the audit table. **D9, D20:** which proxy header to trust.
- **D12:** whitenoise: not needed, nginx serves the static files. **D13:** `var/` moves out of the code folder.
- **D45:** 200 MB analysis files come in Milestone 8. Until then a request stays at 40 MB, and DEPLOY.md names the values to raise.
- **D2, D21, D22, D27:** Google's real address, `ADMIN_URL`, and `promote_admin` for the first admin.
- **D90, D91:** backup and restore for PostgreSQL.
- **Older plans:** `check_rules` every night and a lock timeout (3b), a limit on writes (4), nginx's body limit and a watch on the disk (5).

## The setup

- **Debian 13**, supported until June 2030. PostgreSQL 17, Python 3.13 and nginx are its own packages. *Rejected: Ubuntu 26.04 (PostgreSQL 18).* Our tests must first pass on Python 3.13; the laptop has 3.14.
- **nginx and certbot** (Let's Encrypt). gunicorn's own guide recommends nginx, to hold back slow clients. *Rejected: Caddy (simpler, but not what gunicorn's guide describes).*
- **gunicorn**, 2 processes of 4 threads, on a socket only nginx can open. *Rejected: uWSGI (maintenance only).*
- **PostgreSQL 17** on the same machine, local socket only. *Rejected: SQLite (no database users, so no D17).*
- **systemd** runs the site, locked down to its own folders, and the nightly jobs. *Rejected: Docker (one more layer to update, for one app).*
- **Size:** 2 GB of RAM works; take 4 GB, for several photo uploads at once. 40 GB of disk.
- **Cost: about €7 to 9 a month with VAT.** Hetzner starts at €5.49 to 5.99 without VAT, plus about €0.50 for IPv4. A domain is roughly €10 to 15 a year, or free under the IEEE branch's. Mail, off-site copies and the alarm fit in free plans.

## Production settings

- **`SITE_ENV`** is `local` or `production`, without a default, so a forgotten value stops the site. Your `.env` needs one new line: `SITE_ENV=local`. `local` accepts only this computer and private network addresses.
- **`production` refuses to start**, for every command, with: `DEBUG` on, a short or example secret key, a host that is missing, `*` or an IP address, a database other than PostgreSQL, insecure cookies, or mail that goes to the terminal. gunicorn also refuses when its database user could change the audit table.
- **`check --deploy` clean**, with one warning silenced on purpose: HSTS preload is hard to undo. HSTS grows from an hour to a week to a year.
- **CSP:** only our own scripts, styles, fonts and images; the one inline script by its hash; style attributes allowed for the bars; Google allowed as a form target. A few lines of our own, until Django 6's built-in version. *Rejected: django-csp (a dependency for one fixed header).*
- **Secrets** are in `/etc/uav-hub/`, split by who needs them. `.env` is not read in production. The code folder belongs to root, and the site cannot write to it.
- **Error pages:** 400, 403, 404, 429 and 500 come with 7a, in the site's look, without a database query. nginx's own two, 413 (too large) and 502 (restarting), come with `deploy/`.
- **Logs:** nginx writes time, method, path, status and duration; no address, no query, and no secret from a reset or confirmation link. PostgreSQL logs no statements or row values. Our log masks e-mails and drops the text of database errors. nginx's error log does hold addresses; it is kept 14 days.

## The audit table

- **Three database users, without passwords** (PostgreSQL trusts the Linux user of the same name): `uavhub_owner` owns the tables and migrates; `uavhub` runs the site; `uavhub_backup` only reads.
- `uavhub` may add and read audit events, nothing else. It owns nothing and belongs to no other role, so it cannot give itself more.
- **`db_privileges`** sets the rights after every migration from an explicit list; `--check` runs before each start.
- **Not stopped by this:** someone inside the app could add false events, and root can change everything. The off-site copies are the evidence for that case.

## Rate limits and the real address

- **60 writes a minute per user**, 10 of them with files, through allauth's limiter, which we already have. It runs before the upload is read; a write by somebody not signed in stops there too. *Rejected: django-ratelimit (it refuses our database cache).*
- The cache table keeps only 300 rows today, so junk sign-ins could push out real counters. It gets room for 100,000.
- **nginx:** 1 MB per request, 41 MB only where files are uploaded, and a wide limit per address, because the whole team may share one on campus.
- **Address:** nginx overwrites the address and https headers, whatever the client sent. The app reads them only in production, where nobody but nginx can reach it. Audit trail and sign-in limits use the same function.

## From SQLite to PostgreSQL

- **Method:** stop the site, last `backup`, `restore_backup` on the server, `migrate`, then a new command, `move_database`, run by the owner in one transaction. It keeps ids, dates and deleted rows, and resets the id counters. Everybody signs in again.
- *Rejected: `dumpdata` (its JSON cuts times to milliseconds) and pgloader (its own column types).*
- **Comparison:** every table, row by row and value by value; the SHA-256 of every file. The export and the results CSV must be byte for byte the same from both databases, and `check_rules` must find nothing new.
- **The way back:** the SQLite file is never written to; two settings return to it. Once people have worked on PostgreSQL, `move_database` runs the other way. After 30 good days the old file, the archive and their copies on the server are deleted.

## Backups

- **`backup`** uses `pg_dump` in place of the SQLite copy and records the rows per table from the same moment. Sessions stay out. The site cannot touch the archives.
- **`restore_backup`** loads into a new, empty database as `uavhub_owner`, never as PostgreSQL's administrator, and compares the counts. Old SQLite archives still work.
- **Every night at 03:30:** `check_rules`, then `backup`, then an off-site copy to Backblaze B2 (10 GB free), encrypted with `age` and sent by `rclone`, both Debian packages. The server has no key that opens it. B2's Object Lock keeps each copy 30 days, even from a stolen server.
- **Alarm:** no "done" at Healthchecks.io (free) by morning, or a disk over 70 %, means an e-mail to the admins. The message holds no data.

## E-mail

- **Sent today**, all by allauth, into the terminal: confirm your address, reset your password, "you already have an account", "no account with this address". Nobody is told about a new sign-up; admins see it on the Team page.
- **Needed for password resets:** a mail service, a sender on our domain (SPF, DKIM, DMARC), and port 587, because Hetzner blocks 25 and 465. *Suggested: Brevo, free up to 300 a day. Rejected: our own mail server (likely to land in spam).*
- A silent mail server gives a clear message after 10 seconds. "No account with this address" is switched off, so nobody can make the site write to strangers.
- **Without mail:** Google sign-in, or `manage.py changepassword` on the server.

## docs/DEPLOY.md

- **Numbered steps** from an empty server to the first sign-in, each with what you should see. SSH by key, no root login, a firewall, automatic security updates. nginx, systemd and script files are in `deploy/`.
- **Update:** backup, fetch a tagged version, install, migrate, set rights, `check --deploy`, restart, open three pages. Project code never runs as root. **Rollback:** the previous tag; if a migration ran, the backup from the first step.
- **Every month:** restore the newest off-site copy, disk, Debian updates, outdated Python packages (they bring their own image and database libraries, which Debian does not patch), certificate, accounts.

## The rehearsal

- **WSL2 with Debian 13** on this laptop: the real nginx, gunicorn, PostgreSQL and systemd, with a certificate we sign ourselves and a mail catcher, so no mail leaves. It needs administrator rights, a restart and a few GB, and is removed afterwards with your data in it. *Rejected: Windows versions (there is no systemd, and gunicorn needs Linux).*
- **I follow DEPLOY.md word for word** and fix it where it is wrong. Then: all tests on Python 3.13; forged headers; update and rollback; a killed process; a full disk; a restore from the encrypted copy alone; the move and the way back.
- **Unproven until the real server:** Let's Encrypt and its renewal, DNS, whether METU accepts our mail, the provider's firewall, Google sign-in on the real address, the real copy to B2, and speed from Cyprus.

## Demo day

- **`tools/demo.ps1`** restores a fresh backup into a temporary folder and runs the site from it, with `DEBUG` off and all settings in that window only. Your `.env` and database are not touched.
- **In the copy**, every real account loses its password and session, and four demo accounts get random ones: an admin for you, three members for the phones. This matters because the connection is not encrypted (http).
- **Phones:** Windows' own hotspot gives the laptop the address `192.168.137.1`, for up to 8 devices. The site listens only there, not on campus Wi-Fi, and the firewall rule allows only the hotspot. Fallback: your phone's hotspot. Try both the day before.
- **`docs/DEMO.md`, one page, 10 minutes:** the V-model and one trace (2), a step on the rail (1), a teammate logs a test with a photo and it appears in Test analysis (3), mass budget and a broken rule's banner (2), score and Activity (1), "do we use it?" (1).
- **Undo:** `demo.ps1 -Clean` removes folder and firewall rule, also after a crash, and shows that nothing is left. Then switch off the hotspot.

## Tests

- **Settings:** each unsafe value stops the start; headers on pages, downloads and errors; no CSP violation on any page, Django admin included; marked personal data and link secrets never reach a log.
- **PostgreSQL 17 as the real `uavhub`:** adding an event works; update, delete, truncate, alter, drop and grant fail; every app can still save; a table without rights is reported.
- **Limits:** the 61st write saves nothing; users do not share a count; forged headers change nothing.
- **Data:** there and back gives the original; one changed value, missing row or changed file is found; the first save after the move works. The Milestone 6 backup tests run on PostgreSQL too.
- **Demo:** no real account can sign in, and the script refuses any database outside its folder.

## Commits

1. `SITE_ENV`, its checks for `local`, and the error pages (design QA).
2. The demo script and page, tried with a phone. **Then you can show the site.**
3. Production settings, CSP and logs.
4. The real address and the limit on writes.
5. `psycopg`, `db_privileges` and the tests with real database users.
6. `backup` and `restore_backup` for PostgreSQL.
7. `move_database` and the comparison.
8. `deploy/` and `docs/DEPLOY.md`.
9. The rehearsal and its corrections; SPEC, README, DECISIONS.

## Questions

1. **Two new dependencies:** `gunicorn` (server) and `psycopg[binary]` (server, and tests here)? *Yes; nothing else is added.*
2. **May I install WSL2 with Debian 13** for the rehearsal? *Yes; without it nginx, systemd and DEPLOY.md stay unproven.*
3. **The address:** a subdomain of the IEEE branch, or our own domain? *Ask the branch first. They must be willing to add DNS records for mail.*
4. **Off-site copies at Backblaze B2**, encrypted before they leave? *Yes. The other way, a weekly copy to your laptop, stops when you forget it.*
5. **Who is the second person** with server access and the backup key? *One other member. Losing the only key loses every off-site copy.*
6. **Wait with commits 3 to 9 until the team agrees?** *Decided by Tunay, 2026-12-30: yes.* Questions 1 to 5 stay open until then.

## Sources

[Hetzner prices](https://www.hetzner.com/cloud/) and [mail ports](https://docs.hetzner.com/cloud/servers/faq/), [Debian 13](https://www.debian.org/releases/trixie/), [gunicorn](https://gunicorn.org/deploy/), B2 [prices](https://www.backblaze.com/cloud-storage/pricing) and [key rights](https://www.backblaze.com/docs/cloud-storage-application-key-capabilities), [Brevo](https://www.brevo.com/free-smtp-server), [Healthchecks.io](https://healthchecks.io/pricing/), [Windows hotspot](https://support.microsoft.com/en-us/windows/use-your-windows-device-as-a-mobile-hotspot-c89b0fad-72d5-41e8-f7ea-406ad9036b85). The IPv4 price and the 8-device limit come from third parties; domain prices and RAM needs are my estimates, and the rehearsal measures the RAM.
