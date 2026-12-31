# Backup and restore

On your own computer. On a server the same is done by [`DEPLOY.md`](../DEPLOY.md), chapters 8 and 9.

## Make a backup

```bash
python manage.py backup                      # into BACKUP_DIR, by default var/backups
python manage.py backup --to E:/uav-backups  # into another folder, e.g. an encrypted USB disk
```

It is safe while the site is running. One run writes one `uav-hub-<date and time in UTC>.zip` with the database, every uploaded file and a list of checksums. The archive gets its name only after it was read back and compared with that list; a run that fails leaves no archive and removes none. The newest 10 archives stay, and the newest of each of the last 6 months (`--keep`, `--keep-months`).

- **An archive holds personal data and password hashes, and it is not encrypted.** Never put one in git or in a shared folder.
- `var/backups` is on the same disk as the database. Copy archives to another, encrypted disk.
- `.env` is not in the archive. Keep a copy of it in a password manager.
- Do not run `sweep_media --delete` at the same time.

## Restore a backup

1. Stop the site.
2. `python manage.py restore_backup <the .zip> --to <a new folder>`, e.g. `--to var/restored-2027-01-15`. It checks the archive and everything it unpacks, and refuses a folder that is not empty. The old data stays where it is.
3. Put the two lines it prints (`DATABASE_URL` and `MEDIA_ROOT`) into `.env`. Keep the old lines as comments: they are the way back.
4. `python manage.py migrate`, `python manage.py createcachetable`, `python manage.py check_rules`, then `python manage.py sweep_media`, which only reports: it should find no missing file.
5. Start the site, sign in, and look at the newest log entries and a photo. What was entered after the backup is not there.

**On a new computer,** set the project up first, up to the step with `SECRET_KEY` ([README](../../README.md#run-it-on-your-computer)), with the old `.env` if you have it. Then start at step 2.

**Try a restore once every few months:** it changes nothing on the live site as long as `.env` stays the same.

## On PostgreSQL (a server)

The same two commands use `pg_dump` and `pg_restore`; `POSTGRESQL_BIN` names their folder if the PATH does not. The archive also holds an SQLite copy, so the same `restore_backup --to` opens it on a computer without PostgreSQL ([`DEPLOY.md`](../DEPLOY.md), chapter 9).

- The user who makes the backups sets `COMMANDS_ONLY=True` and gets none of the site's secrets: `.env.example` says what is left.
- A restore needs a new, empty database (`deploy/database.sql`) and runs as the owner of the tables: `restore_backup <the .zip> --to <a new folder> --database <its name>`. Only restore archives this site made itself: a PostgreSQL archive can run SQL.

## Move between SQLite and PostgreSQL

`move_database --from <file>` fills a PostgreSQL database that was only just migrated, and `move_database --to <new file>` writes it back into an SQLite file. `DATABASE_URL` names the PostgreSQL database, as the owner of its tables. Every value is compared, and any difference undoes the whole move. An archive from a laptop comes to a server with `restore_backup`, then `migrate`, `createcachetable`, `move_database --from`, `db_privileges` and `check_rules`.
