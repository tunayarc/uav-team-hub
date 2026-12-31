# Milestone 7: a site somebody else can deploy (SPEC §12)

Status: **7a (the demo) is done, 2026-12-30. 7b (the handover) is done on our side, 2026-12-31; the trial on the server is next.** 7b was revised and approved by Tunay on 2026-12-31, **with three additions: the archives are out of the site's reach, a real PostgreSQL from commit 5 on, and Tunay as the second person.** The team approved the site (D97). The team leader, who owns the VPS, and one more computer engineering student deploy it and look after it; both have access to the server, and we do not touch it (D99). 7b is therefore a handover. The earlier plan, for a new Debian server of ours, is in git (`f4858dd`); `milestone-7-review.md` is its security review, and the section "Security" says what changed since.

**Goal:** these two can deploy, update, back up and restore the site with `docs/DEPLOY.md` alone, without asking us. Where this plan says "the team leader" or "he" about work on the server, it means either of them.

## What stays ours, and what is his

- **Ours, in the app:** production settings and their start-up checks, CSP, logs without personal data, the real client address, write limits, PostgreSQL, the rights on the audit table, `backup`, `restore_backup`, `move_database`, tagged releases.
- **His:** system, web server, certificate, address, mail service, off-site copies, monitoring, when to update.
- **Dropped:** Hetzner, Debian 13 as a must, the Backblaze account, Healthchecks.io, the firewall and SSH steps, the WSL2 installation. What is still useful becomes a suggestion in the guide.

## Production settings

- **`SITE_ENV=production`** counts only from the process environment; `.env` is not read then. So it works the same with systemd, a container or a control panel.
- **It refuses to start**, with a sentence that names the setting, for: `DEBUG` on; a short or example secret key; a host that is missing, `*` or an IP address; a database other than PostgreSQL; mail that goes to the terminal; no client address header; a data folder inside the code.
- **The web process also refuses** when its database user could change the audit table (`config/wsgi.py`; `asgi.py` gets the same check).
- **`check --deploy` is clean**, with two warnings silenced on purpose: HSTS preload and HSTS for subdomains, because the domain is not ours. HSTS starts at one hour; the guide says when to raise it.
- **CSP, sent by the app**, so it does not depend on the web server: only our own scripts, styles, fonts and images; the one inline script by its hash; Google as a form target.
- **Static files get a hash in their name** in production, so no browser keeps old CSS after an update. His web server serves the folder; whitenoise is still not needed (D12).
- **Logs go to standard error:** no e-mail address, client address, form value or database row. A forgotten setting never prints its value.
- **`requirements.txt` becomes what the server installs**, with `gunicorn` and `psycopg[binary]`. pytest and ruff move to `requirements-dev.txt`.

## The real address and the limits

- **One setting, `CLIENT_IP_HEADER`** (for example `X-Real-IP`): the app reads exactly one address from it, for the audit trail and the sign-in limits alike. It works with any web server, and with Cloudflare in front, because his web server decides what goes into the header.
- **A missing or unreadable header stops the request** with an error page and a clear log line. A wrong setup shows on the first page, not months later in the audit trail.
- **60 writes a minute per user**, 10 of them with files, with the limiter allauth already has, checked before the upload is read. The counter table gets room for 100,000 rows.
- **The app itself refuses a request over 41 MB** before reading it. The limit in the web server becomes a second one, so forgetting it is not dangerous.

## PostgreSQL and the audit table

- **Version 14 or newer**, the oldest that Django 5.2 accepts. His existing PostgreSQL is fine: we need one database and two users, and no setting that touches his other databases.
- **Two database users instead of three:** `uavhub_owner` owns the tables, migrates and restores; `uavhub` runs the site and reads for the backup. The third would have needed `pg_read_all_data`, which on a shared PostgreSQL can reach his other databases too. What protects the archives is a separate *Linux* user (next section).
- **`db_privileges`** gives `uavhub` its rights after every migration, from an explicit list: on audit events only read and add. `--check` reports any right too many or too few.
- **Sign-in to the database** by password (recommended) or by Linux user; it is part of `DATABASE_URL`. The Linux user `uavhub-backup` has no database user of that name, so a sign-in by Linux user needs a map in `pg_ident.conf`; `deploy/postgresql.sql` has the lines. The password is tested on this laptop, the map in the rehearsal of commit 9.
- **The jobs get no secrets of the site.** With `COMMANDS_ONLY=True` a command needs only `SITE_ENV`, `DATABASE_URL`, `VAR_DIR`, `BACKUP_DIR` and `MEDIA_ROOT` if the site sets it. The web process refuses to start with it (D103).
- **PostgreSQL's log** can hold row values when a statement fails. The example turns that off for our two users only, not for the machine.

## Backup, restore and `move_database`

- **`backup`** uses `pg_dump`, in the same verified zip as today (D90), without sessions. The zip also holds an SQLite copy from the same moment, so it opens on Tunay's laptop without PostgreSQL (D105). It prints the archive's SHA-256. It ends with an error code when anything is wrong, so any monitoring can use it.
- **The archives are out of the site's reach. Must:**
  - The nightly job runs as its own Linux user, `uavhub-backup`; the site runs as `uavhub`. Both use the database user `uavhub`, because reading is all a backup needs.
  - `BACKUP_DIR` belongs to `uavhub-backup`, mode 0700, in a folder that belongs to root, outside the site's data folder. So the web process can neither read, change, rename nor delete an archive.
  - `uavhub-backup` is in the group `uavhub`, so it can read the uploads (files 0640, folders 0750) and not change them. The code belongs to root: a break-in through the site cannot change the program the job runs.
  - `check_rules` writes to the audit trail, so it stays with the user `uavhub`.
  - **The app checks it:** in production `BACKUP_DIR` must be set and lie outside the data folder, and the web process refuses to start when it could write there.
- **After a restore the uploads belong to the user who ran it.** The command sets the modes (folders 0750, files 0640); the guide has the commands for owner and group and a proof, and the rehearsal runs both.
- **`restore_backup`** loads into a new, empty database as `uavhub_owner`, never as PostgreSQL's administrator, compares the row counts, and prints the two settings that switch the site (D91). SQLite archives still work.
- **`move_database`** copies SQLite to PostgreSQL in one transaction, and back. It keeps ids, dates and deleted rows, resets the id counters and compares every table value by value. It refuses a target that holds more than a fresh `migrate` puts there, and a source from another version of the code.
- **Why the way back stays:** if the server is ever gone, the site runs again on a laptop, without PostgreSQL.

## docs/DEPLOY.md

For an experienced admin: short, commands to copy, no lessons about Linux. Every item is marked **Must** or **Suggestion**. Chapters:

1. **What you get and what it needs**, on one page.
2. **Never skip:**
   - https only.
   - The app can be reached only through the web server: a socket, or a local port no other site on the machine can use.
   - The web server overwrites the client address, host and https headers, whatever the visitor sent.
   - The uploads and the archives are never in a folder the web server serves. The site cannot write to its own code.
   - Secrets are created on the server and readable only by the user who needs them. The password of `uavhub_owner` is in a file the site's Linux user cannot read: with it, a break-in could change the audit trail after all.
   - `db_privileges` after every `migrate`.
   - A backup every night by its own Linux user, into a folder the site's user cannot open; the commands to set it up, and one to prove it (`sudo -u uavhub ls` on the folder must fail).
   - An encrypted copy that leaves the machine, and one restore tried before real data arrives.
3. **Every environment setting:** what it does, must or optional, an example, what happens when it is wrong. A test compares this list with the code, so none can be missing.
4. **First start** with an empty database: users, `migrate`, `createcachetable`, `db_privileges`, the imports, the first admin, `check --deploy`.
5. **Moving the real data** (below).
6. **Updates:** read the release note, backup, fetch the tag, install, `migrate`, `db_privileges`, `collectstatic`, `check --deploy`, restart, check. **Rollback:** the previous tag; if the release note says "migration", the backup from before too, and what was entered since is lost.
7. **Backups:** what is in them, the two Linux users, the nightly order (`check_rules`, `backup`, encrypt for Tunay), how the copy reaches Tunay, restoring, the monthly try.
8. **Checks after deployment:** listed below.
9. **Changing the address:** DNS, certificate, `ALLOWED_HOSTS`, Google's redirect address, the mail sender with SPF, DKIM and DMARC, a redirect from the old name. Everybody signs in again. Nothing in the database holds the address.

**`deploy/` holds examples, and each file says so in its first line:** nginx, a systemd service, a nightly timer, the SQL for the two users, an environment file with placeholders.

**`docs/RELEASES.md`:** for each tag, whether it has a migration, a new setting, or anything to do by hand. He gets the code with a read-only deploy key on GitHub: his server creates it, Tunay adds the public half.

## His choices, and what the app needs from each

- **System:** any 64-bit Linux with Python 3.12 or newer (Debian 12's own 3.11 is too old), something that restarts the app, and something that runs a job at night. *We test: Ubuntu 24.04. Suggested: 1 GB of free memory; the rehearsal measures it.*
- **Web server:** https; the headers above; `/static/` from one folder; requests up to 41 MB; nothing added to our pages, because the CSP blocks injected scripts. The addresses of reset and confirmation links stay out of its log, because whoever reads the link can use it. *Example: nginx.*
- **App server:** any that runs WSGI on Linux. *Example, tested and pinned: gunicorn, 2 processes of 4 threads.*
- **Mail:** SMTP with TLS and a sign-in; a sender his domain allows; link tracking off. Without mail nobody can confirm an address or reset a password. *Any provider.*
- **Off-site copy:** Tunay keeps it (next section); for that the app needs `age` and one read-only SFTP account. *Suggested: a second copy in storage of his choice, encrypted the same way.*
- **Google sign-in:** his own OAuth client for his address. It is a must as soon as one member signed up with Google.

## How the real data reaches him

The whole database and all uploads are about 5 MB today. The archive holds e-mail addresses and password hashes, so it never goes through git, a chat app, e-mail or a cloud drive.

1. **First his trial with an empty database** passes every check. Real data comes only then, into a new database.
2. Tunay stops the site on the laptop, switches to the released tag, and runs `backup`.
3. The team leader opens a temporary SFTP account: Tunay's public key, one upload folder, nothing else. They compare the server's fingerprint in person or on a call.
4. Tunay sends the zip with the `sftp` that Windows has. Both compare the SHA-256.
5. He runs `restore_backup`, `move_database`, `db_privileges`, `check_rules`, and starts the site. Tunay signs in and checks the newest entries and a photo.
6. He closes the account and deletes the zip. The unpacked SQLite copy goes too, once the first own backup has been restored.
7. **From step 2 on, nobody enters anything on the laptop.** Its copy is the way back for 30 days, then it is deleted.

*Without SFTP:* the zip encrypted with `gpg` (it comes with Git for Windows) on a USB stick, handed over in person; the passphrase is said, never written in a message.

**Secrets never travel.** The secret key, database passwords, mail password and Google secret are created on the server or by him. Our `.env` stays here. Passwords go on working, because their hashes do not depend on the secret key.

## The off-site copy, with Tunay

- **The key pair is made on Tunay's laptop** with `age`. Only the public half goes to the server. The private half never leaves Tunay: one copy on the laptop, one in a password manager or on paper in another place. Nobody else gets it, neither the team leader nor the other student.
- **Every night**, after `backup`, the job encrypts the new archive with the public key into a folder `outbox` that belongs to `uavhub-backup`. The last 14 stay there.
- **Tunay's laptop fetches them**, the server never sends: an SFTP account that can only read, sees only `outbox`, and accepts only Tunay's SSH key. So a break-in on the server cannot reach the copies already fetched. Once a week is a must; a scheduled task on the laptop does it, and the guide has the command.
- **Before the first use** both compare the public key and the server's fingerprint on a call, so nobody can put another key in between.
- **Once a month** Tunay decrypts the newest copy and runs the site from it on the laptop, with SQLite. A copy that was never opened is not a backup. `tools/fetch_copies.ps1` fetches the copies, never overwrites one, and complains when the newest is old.
- **If the server is lost:** Tunay decrypts and hands the archive over the way the first data went. The team leader's own restores do not need Tunay: the archives on the server are not encrypted, only locked away.

## Security: what the design still protects

- **Still protected:** against outsiders; against a member or an app admin who wants to change history through the site; against a bug in the app, because its database user cannot change or delete audit events; against a lost off-site copy, because it is encrypted.
- **Not protected:** the team leader and the other student have access to the server. Whoever has root there can read everything and change everything, the audit table too. No setting changes that; it is a matter of trust, and the team should know it. The same goes for anybody who breaks into the machine through another of its sites and becomes root.
- **What helps:** Tunay is the second person, with the encrypted copies and their only key. They are evidence against a changed history, and the way out if the people who run the server leave or the server is lost.
- **A break-in through the web process** reaches the live data and the uploads, not the archives.
- **When we would advise a VPS of its own:** other people have root or `sudo` there; the machine runs sites that are not kept up to date; its system gets no more security updates; or our app cannot get its own Linux user and database users. The guide says so as a suggestion.
- **Changed since the review:** findings 12 (B2) and 14 (`pg_read_all_data`) no longer apply; 7, 8, 17 and 20 become musts or examples in the guide; the rest stays as taken.

## The rehearsal

**WSL2 is not worth it now.** Three smaller steps prove more, and need no administrator rights and no restart:

1. **On this laptop, from commit 5 on:** PostgreSQL's official zip version for Windows, unpacked in a temporary folder outside the repository, no installation. All tests against it as the two real users; `move_database` there and back; `backup` and `restore_backup`. With a copy of the real data, never `var/db.sqlite3` itself. Deleted after commit 9.
2. **On a fresh Linux machine, with invented data:** a GitHub Actions job on Ubuntu 24.04 runs the commands of DEPLOY.md in their order, with the files of `deploy/`: first start, move, forged headers, update, rollback, restore, a killed process, and the tests on Python 3.12 and 3.14. The machine is thrown away after each run. It then runs for every release, so he only gets versions that passed. Agreed in principle by Tunay; **asked again at commit 9, before the branch is pushed.** Our minutes on GitHub's free plan are enough (2,000 a month).
3. **On his server, with an empty database,** by himself, at a test address. Only this proves that the guide can be understood without us, and that his choices fit. What he has to ask is an error in the guide, and we correct it.

- **WSL2 becomes worth it** only if you do not want to push a branch, or if step 2 fails in a way we cannot find from its log.
- **Still unproven after steps 1 and 2:** the certificate, DNS, whether METU accepts the mail, Google on the real address, speed from Cyprus. Those are in the checks after deployment.

## Checks after deployment

- `http` leads to `https`; a wrong host name gets no page; a photo's address without sign-in leads to the sign-in page.
- An admin changes something: Activity shows their own address, also when the request carries a forged header.
- `db_privileges --check` and `check --deploy` report nothing.
- A password reset arrives at a METU address. Google sign-in works. Six photos can be uploaded at once.
- The machine restarts and the site comes back. The nightly job has run, and its archive can be restored.

## Questions for the two who deploy

Only those whose answer changes our code. **We do not wait for the answers:** commits 8 and 9 use the assumptions, and if an answer differs later, we change that part. The questions are in README.md, where both see them.

1. **Does the site get a host name of its own**, like `uav.example.org`, not a path like `example.org/uav`? *Assumed: its own. A path means changes to addresses and cookies.*
2. **Does he run it directly on Linux, or in containers?** *Assumed: directly. Containers mean a Dockerfile, an image with `pg_dump`, and another rehearsal.*
3. **Can we have PostgreSQL 14 or newer, with two users of our own? Which version?** *Assumed: yes; we test with his version. Without two users the audit table loses its protection.*
4. **Does his mail service accept SMTP?** *Assumed: yes. Only a web API would mean one more dependency.*

## Commits

**Done** (3 to 5, Tunay's review, then 6 and 7):

3. Production settings, start-up checks, CSP, static file names, logs, the split requirements.
4. The real address, the write limit and the size limit.
5. `psycopg`, `db_privileges`, the portable PostgreSQL and the tests on it as the two real users.
6. `backup` and `restore_backup` for PostgreSQL.
7. `move_database` and the comparison.

**On the assumptions above:**

8. *(done)* `docs/DEPLOY.md`, `deploy/`, `docs/RELEASES.md`.
9. *(done; the rehearsal passed on 2026-12-31 with `faf9ef4` and again with `7709938`)* Rehearsal step 2 with its corrections; SPEC §12, README, CLAUDE.md, DECISIONS; the first tag (Tunay makes it).

**After commit 9, as a separate task:** the full rewrite of README.md. *(Done 2026-12-31, D109.)*

**Then, not by us:** the trial on the server, our corrections, the move of the real data.

## Tests

- **Settings:** every unsafe value stops the start and names its setting; headers on pages, downloads and errors; no CSP violation on any page, Django admin included; marked personal data and link secrets never reach our log.
- **PostgreSQL, as the real `uavhub`:** adding an event works; update, delete, truncate, alter, drop and grant fail; every app can still save; a new table without rights is reported.
- **Limits:** the 61st write saves nothing; users do not share a count; forged headers change nothing; a request without the header is refused.
- **Data:** there and back gives the original; one changed value, missing row or changed file is found; the first save after the move works.

## Sources

[PostgreSQL for Windows, with the zip version](https://www.postgresql.org/download/windows/), [predefined roles](https://www.postgresql.org/docs/current/predefined-roles.html), [GitHub Actions minutes](https://docs.github.com/en/billing/concepts/product-billing/github-actions), [WSL needs a restart](https://learn.microsoft.com/en-us/windows/wsl/troubleshooting). Django's oldest PostgreSQL version and each package's oldest Python version were read from the installed packages. The 1 GB of memory is an estimate.
