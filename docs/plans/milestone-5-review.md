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
