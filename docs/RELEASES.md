# Releases

One entry per version, newest first. A server runs only versions from this list, and each of them has passed the rehearsal (`.github/workflows/rehearsal.yml`). How to update: [`DEPLOY.md`](DEPLOY.md), chapter 7.

Every entry answers three questions:

- **Migration:** does the database change? If yes, the way back needs the backup from before.
- **New setting:** does a file in `/etc/uav-hub` need a new line?
- **By hand:** anything the commands of chapter 7 do not do, such as a new file in `/etc/systemd/system`.

Versions are `v<major>.<minor>.<patch>`: patch for corrections, minor for new pages and functions, major when there is something to do by hand.

## v1.0.0 (not released yet)

The first version for a server. It gets its tag once the rehearsal has passed.

- **Migration:** all of them, on an empty database.
- **New setting:** all of them (`DEPLOY.md`, chapter 3).
- **By hand:** the whole of `DEPLOY.md`.
