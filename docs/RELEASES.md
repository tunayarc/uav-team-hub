# Releases

One entry per version, newest first. A server runs only versions from this list, and each of them has passed the rehearsal (`.github/workflows/rehearsal.yml`). How to update: [`DEPLOY.md`](DEPLOY.md), chapter 7.

Every entry answers three questions about the update from the version below it. A first installation always follows the whole of `DEPLOY.md`.

- **Migration:** does the database change? If yes, the way back needs the backup from before.
- **New setting:** does a file in `/etc/uav-hub` need a new line?
- **By hand:** anything the commands of chapter 7 do not do, such as a new file in `/etc/systemd/system`.

Versions are `v<major>.<minor>.<patch>`: patch for corrections, minor for new pages and functions, major when there is something to do by hand.

## v1.0.1 (2026-12-31)

**Install this version first.** One internet address may now try to sign up 30 times an hour, not 10, so that the whole team can sign up in one room.

- **Migration:** none.
- **New setting:** none.
- **By hand:** nothing.

## v1.0.0 (2026-12-31)

The first version for a server: every page of the site, the nightly backup with its encrypted copy, and the guide. The guide's commands have passed the rehearsal on Ubuntu 24.04 with PostgreSQL 16. Nobody has run it on a real server yet, so start with the trial on an empty database (`DEPLOY.md`, chapter 4).

- **Migration:** all of them, on an empty database.
- **New setting:** all of them (`DEPLOY.md`, chapter 3).
- **By hand:** the whole of `DEPLOY.md`.
