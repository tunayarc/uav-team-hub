# Milestone 6: export and backup (SPEC §10, §11; D45, D63)

Status: **done 2026-12-30** (QA: `docs/design/qa/2026-12-30-milestone-6.md`). Approved by Tunay, 2026-12-30, with the five recommendations and the changes listed at the end. No new dependency: Python's `sqlite3`, `zipfile`, `hashlib` and `csv`, plus the installed `git`.

## Backup: `python manage.py backup`

- **Contents:** one `uav-hub-<UTC date and time>.zip` with `db.sqlite3`, all of `MEDIA_ROOT` (datasheet PDFs too) and `manifest.json` (size and SHA-256 of every file, code commit, migrations). `.env` is not in it; keep a copy of it separately.
- **Safe while the site runs:** SQLite's backup API copies the database first, then the media are copied. An upload writes its files before its rows, so every file the copy names is already on disk. Do not run `sweep_media --delete` at the same time.
- **Verified before it counts:** `integrity_check` and `foreign_key_check` on the copy; then the zip is read again and its file count and checksums are compared with the manifest. Only then does `.partial` become `.zip`. If a row names a file that was already missing, the archive is kept, the file is listed, the command exits with an error and no old archive is removed.
- **Where:** `BACKUP_DIR`, by default `var/backups` (ignored by git). It refuses any other folder in this repository, and `MEDIA_ROOT`. The default is on the same disk, so the README says to copy archives to a second, encrypted disk. The archives are not encrypted themselves; on Linux only the app user can read them.
- **How many:** the newest 10, plus the newest of each of the last 6 months. Old ones go only after a new one is verified, and only files with our name pattern.
- **Disk full or interrupted:** free space is checked first. A failure later removes the `.partial`, leaves older archives alone and exits with an error. After a power cut, a later run removes partials older than a day.

## Restore: `python manage.py restore_backup <zip> --to <empty folder>`

- It checks the manifest and the paths inside the zip, unpacks, and runs the same checks again. It refuses a folder that is not empty, so it can never overwrite the live data. It works without an existing database.
- **README steps:** 1. stop the site; 2. restore into a new folder; 3. point `DATABASE_URL` and `MEDIA_ROOT` in `.env` at it; 4. run `migrate`, `check_rules` and `sweep_media` (report only); 5. start and look. To go back, restore the two old lines.
- **PostgreSQL (Milestone 7):** `pg_dump` and `pg_restore` replace the SQLite copy, run by the database owner and not the app's restricted user (D17). The test restores into an empty database. The media, manifest and retention stay. Until then `backup` refuses a PostgreSQL database with a clear message.
- **Milestone 8:** every archive holds all media, so 200 MB analysis files (D45) mean the number kept must be looked at again. Files are already copied in chunks, never loaded whole.

## Export: `python manage.py export_log <dir> [--init] [--commit] [--push]`

**The mirror starts private and becomes public later, with its whole git history. So every export must be fit for the public from the first commit.**

- **A choice per log entry:** "Include in the export", off by default, set by whoever may edit the entry (its author or an admin), audited like every other field. Beside it: "The export may become public. Check the text and photos for names, faces, phone numbers and places. What was exported stays in its history." Seeded entries start off too.
- An entry without it sends nothing out: no text, no photo, no test result. The command prints how many live entries it left out.
- **`log/YYYY/YYYY-MM-DD-<slug>-<id>.md`:** front matter (SPEC's fields, plus title, subteam, flight, measurements, other values and photo captions), then the text as typed. The id is an addition to SPEC: two entries with one date and title cannot collide.
- **`images/<entry id>/<photo id>.webp`:** the full-size photos of the included entries, already without EXIF and GPS.
- **`data/`:** `test-results.csv` (one row per result of an included entry), `inventory.csv` (one per part type, with unit counts), `progress.csv` (one per step) and `components.csv`.
- **Free-text columns kept in the CSVs**, and why. No other free text is in them:
  - Entry **title** and **configuration** (test results): without them nobody knows what was tested. Only from entries someone chose to include.
  - Part **name**, **manufacturer** and **revision** (inventory, components): they say what the part is.
  - Step **text** (progress): the step itself. Phase names, capabilities and model elements come from `data/model.json`.
- **Free text left out of the CSVs:** part notes, the "not in use" note, specs, datasheet links (they can point at a private Drive), unit labels, serials and notes, reasons.
- **Also written:** a README ("generated, do not edit"), `.gitattributes` (same bytes on Windows and Linux) and `.uav-export.json` (the clone's marker and the list of files written).
- **Left out:** analyses until Milestone 8, datasheet PDFs (D63; their titles too), part photos, and **rules, score and scenarios**. The score rests on assumptions about other teams and would read as a prediction; rule confirmations carry names and notes; the rulebook data is already in this repository.

**Personal data the app holds**
- **Never exported:** entries not marked for the export; e-mails, password hashes, sessions, Google account data; role, department, sign-in and approval dates; the audit trail (actor, IP, reasons, before and after); deleted entries, photos, parts and steps; unit serial numbers and notes.
- **Names:** entry author (also the prototype's author label), who ticked or added a step, element owners, uploaders and editors. None is exported; the entry's subteam is, instead.
- **Free text and photos** can still name or show people. An e-mail address in any text becomes `[e-mail removed]` and the command lists the entry. Names in text and faces in photos cannot be found reliably: the team must check them.
- **Git itself:** a commit carries its author's e-mail, and yours is a real address. Export commits use a neutral name and address, and messages hold only counts.

**Same data, same files**
- No export time in any file; fixed sorting done in Python (databases sort Turkish letters differently); fixed number format. Nothing changed means no commit.
- **Edited:** the same file changes. **Renamed or re-dated:** the old file goes and the new one comes in one commit. **Deleted, or no longer included:** its file and photos go in the next export, but **the clone's git history keeps them**; a real removal means rewriting that history by hand.
- Markdown is UTF-8; file names are ASCII (ç → c, ı → i). CSVs have a BOM for Excel, and text starting with `=`, `+`, `-` or `@` gets a leading `'`.

**Guards**
- `<dir>` must be the top of its own git clone with our marker. `--init` sets the marker once, only in an empty clone. This repository, any folder in or above it, and any clone with the same remote are refused.
- It removes only files listed from its last run. A file edited by hand stops the export and is named.
- `--commit` commits only the exported files. `--push` needs `--commit` and never forces; if it fails, the commit stays for the next push.
- Each export that changes files writes one audit event (`export.run`: counts and commit), which needs a small migration for the new action code.

## CSV exports that exist today

Only one: the component list (**Inventory → Component list → Download CSV**), with BOM and formula guard. The export reuses its function, and the two helpers move to `core`. New: `test-results.csv`, also as **Download CSV** on Test analysis (SPEC §7), and the inventory and progress files, in the export only.

## Tests

- **Backup:** round trip into an empty folder (every table's rows and every file equal, Turkish text included); a write during the copy; a damaged zip; a missing media file; a full disk; an interruption; retention; refused folders.
- **Restore:** non-empty folder, `../` paths in the zip, no database present.
- **Export:** two runs give identical bytes; edit, rename, re-date and delete; a scene where every personal field holds a unique marker and none appears in any file or commit; Turkish names; formulas; the choice per entry (roles, audit, default off); every guard; commit and push against a local bare repository, never GitHub.

## Commits

1. CSV helpers in `core`; test results CSV with its button (page snapshots updated).
2. `backup` with verification and retention.
3. `restore_backup`, the round-trip test and the README steps.
4. The choice per entry (a migration of the log) and the export's files, with the privacy test.
5. Target guards, `--init`, `--commit`, `--push` and the audit event.

Then Tunay backs up with the new command and says "done" before the real database is migrated.

6. A real backup, restore and export on this laptop; design QA of the changed page; SPEC, README, DECISIONS.

## Decided (Tunay, 2026-12-30)

1. **The subteam instead of the author's name** in the export.
2. **`uav-team-log` starts private** and becomes public once the team really uses the site. Tunay creates it; the command only needs the path of its clone.
3. **CSVs use commas.** On a computer with Turkish settings, open them with Data → From Text/CSV; the README says so.
4. **10 archives plus 6 monthly ones**, looked at again in Milestone 8.
5. **The `var/db-before-*.sqlite3` copies** are deleted by Tunay after the first verified backup.

Changes he added to the plan:

- The choice per entry, and an export fit for the public from the first commit.
- No free-text notes of the inventory or the progress rail in the CSVs.
- Milestone 7 prepares the server and deploys nothing (SPEC §12).
- After commit 5: inventory, components and progress are always exported, and the README says what that shows competitors; Download CSV on Test analysis keeps every live entry; the real `uav-team-log` is created only when the team starts using the site, so commit 6 tried the export with a temporary clone (D94).
- The checklist `docs/GOING_PUBLIC.md`, for the export and for this repository. A checklist only: no history is changed.
