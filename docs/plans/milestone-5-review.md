# Milestone 5 plan: reviewer reports and outcomes

The `backend-design:schema-reviewer` and `backend-design:security-reviewer` agents read `docs/plans/milestone-5.md` (2026-12-08), before any code. Below are their findings, shortened, each with its outcome. "Accepted" means the plan changed. The section "Review findings" in the plan lists the changes.

## Schema review

| # | Severity | Finding | Outcome |
|---|---|---|---|
| 1 | must | `Sum(mass × count)` in SQL is floating point on SQLite, so the result differs from PostgreSQL. | Accepted: rows in one query, summed in Python with `Decimal`; a test with 0.1 × 3. |
| 2 | must | Django has no on-rollback hook, so `on_commit` cleanup leaves orphan files. | Accepted: files are deleted in an `except` around the DB work; a test makes `audit.record` fail. |
| 3 | must | Image tables have no checks: soft delete, sizes, sha256 length, unique file, live-only `(owner, order)`. Names must use `%(app_label)s_%(class)s`. | Accepted. |
| 4 | must | The part-change history is incomplete: a unit created or deleted on the aircraft is not a `unit.move`, and the category snapshot goes stale. | Accepted: `unit.move`, `unit.create` and `unit.delete` carry status, category, part id, part name and label. Seeded units get a system `unit.create`. A move to the same status writes nothing. |
| 5 | must | An image event that names its owner only in JSON can't be found by an index. | Accepted: the audit target is the owner (part or entry), and the image id goes in the payload. |
| 6 | should | The Q6 rule spans two tables, so concurrent requests can break it. | Accepted: lock the PartType first, then the unit. Spare, ordered, faulty and retired are allowed on a part not in use. |
| 7 | should | `LIKE 'https://%'` ignores case on SQLite and not on PostgreSQL. | Accepted: a `startswith` check; the service lowercases the scheme; a test with `HTTPS://`. |
| 8 | should | Redundant indexes (the FK `pa_node` is already indexed); the tables are tiny. | Accepted: no extra indexes. |
| 9 | should | `search_text` goes stale when units or specs change. | Accepted: one `rebuild_search_text(part)` on every write; `TextField(blank, editable=False)`. |
| 10 | should | Idempotent seeding must also see deleted rows, or it hits the unique `seed_key`. | Accepted, with the field mapping written down. |
| 11 | should | The "not in use" note has no converse check. | Accepted: a second check, and the service clears the note. |
| 12 | should | A race on the unique constraints raises `IntegrityError`; serials should ignore case. | Accepted. |
| 13 | should | Unweighed parts make the margin look better than it is. | Accepted and **corrected by Tunay**: "Mass: at least Y g", "Margin: at most X g", with a test. |
| 14 | consider | A regex check on `seed_key` is not needed in the DB. | Accepted: the importer checks the format. |
| 15 | consider | A `created_by` field. | Not taken: the `part_type.create` event names the creator. |
| 16 | consider | A reverse soft-delete check (no reason without `deleted_at`). | Not taken now: LogEntry has the same gap. It will be added to both in one later migration. |
| 17 | consider | What happens to cycles when a battery changes category. | Accepted: refused while a unit has a cycle count. |
| 18 | consider | Prefetching, and `assertNumQueries` on the list pages. | Accepted. |
| 19 | consider | What NULL and a retired PA node mean. | Accepted: NULL means not linked yet; a retired node is shown "(retired)". |
| 20 | — | The migration claims are right. | No change: `makemigrations --check` runs before every commit. |

## Security review

| # | Severity | Finding | Outcome |
|---|---|---|---|
| 1 | must | Rollback cleanup is wrong; there are crash orphans; soft-deleted photo files stay forever. | Accepted: process in memory, then write under the lock, delete on failure. `sweep_media` (report; `--delete` audited). Deleted photos don't count against the cap; files go with the admin hard-delete command. |
| 2 | must | Bomb handling: the global warning setting, 40 MP RGBA ≈ 160 MB, the size check order, decoders, APNG. | Accepted: `formats=[JPEG, PNG, WEBP]`, a local `catch_warnings`, 25 MP checked right after `open`, `n_frames`, tests for an oversized PNG and APNG. |
| 3 | must | No per-request total; a rate limit; the photo cap is checked outside the lock. | Accepted: a 40 MB request total, files processed one by one, the cap checked under the lock, nginx `client_max_body_size` for M7. **Rate limit not taken:** Milestone 7, as in M4. |
| 4 | should | `copy()` and `convert()` keep `info`; modes; ICC colour; keep Pillow current. | Accepted: a new image with `paste`, `ImageCms` to sRGB, explicit modes, tests for no exif, icc, xmp or GPS. |
| 5 | must/should | The media view: viewer role, a `kind` converter, a deleted owner, cache headers, 304, `safe_join`, a path regex, the nginx `internal` location, no per-owner check by design. | Accepted, all of it. |
| 6 | should | Upload permissions and a private temp directory. | Accepted: 0640, 0750, `var/tmp/`. |
| 7 | should | CSV: prefix text cells only; a leading space before a trigger; content type and file name; M6 reuses the writer. | Accepted. |
| 8 | should | Datasheet URL: userinfo, control characters, one shared validator, show the host, no server fetch. | Accepted. |
| 9 | must | Look children up by their parent in the service; explicit form fields; server-set fields never in forms. | Accepted, with tests using a unit and an image of another part. |
| 10 | should | Filters through a form; cap `q` before folding; rebuild search on a unit delete. | Accepted. |
| 11 | should | The seed must use the same validators, collect all errors first, use one `atomic()`, and live PA nodes only. | Accepted. |
| 12 | consider | Alt text cap; no file names or Pillow text in the audit or the logs; a 16 MB test; confirm `DATA_UPLOAD_MAX_NUMBER_FILES`. | Accepted (Django 5.2 has it; default 100). A duplicate-photo warning is not built now (the sha256 is stored). |

## Corrections from Tunay at approval (2026-12-08)

1. The bound direction (see schema 13).
2. A payload hint under the mass bar.
3. The TPM row matched by a constant key, with a test that fails when `data/model.json` loses it.

## Step 2: migration review (2026-12-27)

`inventory/migrations/0001_initial.py`, with `/backend-design:review-migration`; run on PostgreSQL 17.6 and SQLite.

- **Tables touched:** five new, empty tables (`parttype`, `specrow`, `unit`, `partimage`, `partdocument`). Existing tables are only referenced by foreign keys (`accounts_user`, `arch_node`: tens of rows, a lock of milliseconds). `audit/0006` changes the choices only and emits no SQL.
- **Blocking issues:** none. None of the six dangerous patterns applies: nothing is dropped or renamed, no data is written, and every index and check is made on an empty table.
- **Should fix:** none. Every foreign key has an index. `on_delete` is PROTECT everywhere (Django enforces it; the database has a plain foreign key, which also refuses).
- **Worth considering:** the index on `specrow.part_type_id` repeats the start of the unique `(part_type, order)`. Kept: it is Django's default and the table is tiny.
- **Rollback:** `migrate inventory zero` was run on PostgreSQL and drops the five tables cleanly. Once the inventory holds data, rolling back loses it, and leaves the uploaded files and the audit events behind: take a backup first.
- **Verdict:** safe to merge.

**Constraints on PostgreSQL.** `inventory/tests/test_models.py` breaks each of the 31 constraints through the ORM, and a test fails if a new constraint is not in its list. All pass on both databases. Two differences between them were designed around:
- `startswith` ignores case on SQLite, so the https check is a regex;
- regexes use `[0-9]` and `\Z`, because Python's `\d` matches other digits and its `$` matches before a final newline.

**Concurrency on PostgreSQL** (a one-off script): 8 uploads at once to one part gave 5 documents, 5 files and 3 clear refusals; the unique name, the unit numbers and the in-use rule held in the same way.

**Found in existing code, not changed here:** `arch/services.py:59` (set an owner) and `logbook/services.py:263` (edit or delete a log entry) lock a row together with an optional related row. SQLite ignores the lock; PostgreSQL refuses the query, so both actions would fail on the server (40 of the existing tests fail there). The fix is `select_for_update(of=("self",))` in both places, as the inventory does.

## Step 2: security review of the PDF upload and download rules (2026-12-27)

The `backend-design:security-reviewer` agent read the code of step 2 and the plan's rules for steps 4 and 6. **No P0 and no P1.** Clean: the content check, the size check, path traversal, the download name, reaching a document through another part, the cap under concurrency, cleanup on failure, the audit payload, the read-only admin.

| Severity | Finding | Outcome |
|---|---|---|
| P2 | Behind nginx's `X-Accel-Redirect`, Django's nosniff and `Vary` headers are dropped. | Plan changed (Milestone 7): the headers are repeated in nginx and checked with `curl -I`. |
| P2 | Django reads a whole request body before the view checks the role, so a huge body can fill the disk. | Plan changed: nginx's body limit is required before the site is reachable from outside. Already true of every form of the app; locally only this laptop can reach it. |
| P3 | The role is checked once, not again under the lock as the plan says. | Fixed, with a test for each write. |
| P3 | A title can hold control characters and right-to-left overrides, which stay in the audit trail for good. | Fixed for every text field of the inventory (`core.text.clean_line`), with a test. |
| P3 | Download: a sandbox policy, no 304, a missing file. | Plan changed (step 4). |
| P3 | Files of deleted documents stay and do not count against the cap. | Rule 4. Disk monitoring is noted for Milestone 7. |
| P3 | At the cap, the file is written and then removed. | Not taken: only wasted work, and the check under the lock is the one that counts. |
| P3 | `con.pdf` and similar names pass. | Not taken: browsers handle them, and it is only a download name. |
