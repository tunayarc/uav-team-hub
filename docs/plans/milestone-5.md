# Milestone 5: inventory and images (SPEC §8, §9; §4 M/S items that read the inventory)

Status: **approved 2026-12-08** with the recommended answers to Q1–Q10 and three corrections; **changed 2026-12-27**: datasheet PDFs are in (Q5 = B, D63) and the seed's inventory holds the checked parts (D64). See "Decisions" at the end.

## Context

`/inventory/` is a placeholder today (`core/views.py`, "Milestone 5"). The prototype (`docs/prototype/index.html`, `drawInv`) has the following:
- part cards with a category, a name, the manufacturer, the mass, specs as `Key: value` lines, a datasheet link, the PA node chip and a **To verify** chip;
- units with a status select and notes;
- an "installed mass of 4 kg MTOW" bar with the list of parts not weighed yet;
- a category filter and a folded search;
- up to 3 photos per part.

`data/seed_state.json` has 8 part types (`i1`–`i8`), updated on 2026-12-27 from a check of the real parts (D64). None has a mass: only weighed values go there, and the manufacturers' weights are spec lines ("Datasheet weight: …"). `i3` and `i6` have no datasheet link yet. `i4` and `i5` have two units, the others one, all with status `stock`. Each part is linked to a PA node (`p_fc`, `p_gnss`, `p_jet`, `p_mot`, `p_esc`, `p_bat`×2, `p_rx`).

Milestone 4 left four slots for this milestone:
- an empty `logbook/_images.html` (the place of the log gallery);
- the TPM table's "Current" column, which shows "–";
- `import_seed` reports `later: ["inv"]`;
- the search module's docstring says "parts in M5".

**Pillow** is already pinned (`pillow==13.0.0`), but only in `requirements-dev.txt`, as a dependency of the snapshot tests. It is not installed on a server.

## Scope (from SPEC)

**In (M items):**
1. **Part types** (§8):
   - category (15 codes), name, manufacturer, make/buy (`cots|custom`), revision;
   - mass per unit in grams (measured; empty = not weighed);
   - the linked PA node;
   - specs as ordered key/value rows;
   - a datasheet link (https only) and up to 5 uploaded datasheet PDFs (**Q5**, D63);
   - notes and photos;
   - **in use** (yes/no, with a note why when no).
2. **Units** (§8): label, status (`on_aircraft|ground|spare|ordered|faulty|retired`), notes and an optional serial number. Each unit keeps its own history (the audit trail).
3. CRUD for both: soft deletes with a reason, all audited (rules 3, 4).
4. A **To verify** badge when the mass, the datasheet or the manufacturer is missing. The datasheet counts as present with a link **or** a live uploaded document.
5. The **mass budget**:
   - the sum of mass × units **on aircraft**, against 4000 g MTOW, with the margin;
   - the on-aircraft parts not weighed yet.
   - Ground, spare and other units never count.
6. The **component list**:
   - in-use part types, grouped as On aircraft and Ground equipment;
   - unit counts and masses;
   - CSV export.
7. **Search** (Turkish-folded) and a category filter. Parts join the global search.
8. The **image pipeline** (§9, rule 7):
   - Pillow re-encode that strips EXIF/GPS;
   - longest side ≤ 1600 px, plus a ≤ 400 px thumbnail;
   - the type checked from the bytes, 15 MB maximum;
   - the original never kept;
   - served only to signed-in people.
9. **§4 M:** each PA node shows how many part types are linked to it, and lists them in its details card.
10. **`import_seed`** gains the inventory (D44 mapping: `stock` → `spare`, `installed` → `on_aircraft`).

**In (S items, recommended; see the questions):**
- the TPM "Current" value for take-off mass (§4 S, **Q8**);
- photos on log entries (§6 S, up to 6; **Q4**);
- the battery cycle counter (**Q9**);
- uploaded datasheet PDFs (§8 S; **Q5**, changed to yes on 2026-12-27).

**Out of scope (and where it goes):**
- Custom-part revision history with designed vs measured mass (§8 S): later. The revision stays one text field.
- Links from units to log entries (§8 C): later.
- The take-off-mass **rule check** and its banner (§10b): Milestone 3b. This milestone provides the number it will read (`services.on_aircraft_mass()`).
- The score's "our values" (§10c): Milestone 3c.
- Part changes for the technical-inspection check (§10e, D48): the check is 3b. This milestone records every status change as its own audit event (`unit.move`), with the old and new status and the part's category, so 3b can read them.
- Export of `inventory.csv` and `components.csv` to the GitHub mirror (§10): Milestone 6. The component list CSV download here is the same writer. The uploaded PDFs are **never** exported (third-party documents, D63).
- A restore page for deleted parts, units and photos: later. Admins can restore with a management command (D52-style), audited.
- Image editing (crop, rotate), captions in two languages, drag-to-reorder: not planned.
- `X-Accel-Redirect`/nginx serving: Milestone 7. A setting switch is prepared, see "Images".

## Data model: new app `inventory`

New tables only. Existing tables change in exactly two places, and neither is a data migration:
- `audit.AuditEvent.action`: new choices, an `AlterField` that emits no SQL (as in `audit` 0002–0005; one such migration here);
- **only if Q4 = yes:** a new `logbook.LogImage` table (new rows only, nothing existing touched).

No migration reads or writes existing rows. `import_seed` (a command, not a migration) inserts the seed's parts.

### `PartType`
| Field | Type | Rules |
|---|---|---|
| `category` | CharField(12), choices `fc compute sensor camera radio motor esc prop battery servo power airframe mech gcs other` | check constraint `in (…)` |
| `name` | CharField(120) | trimmed, not blank (check) |
| `manufacturer` | CharField(120), blank | blank ⇒ "To verify" |
| `make` | CharField(8), `cots|custom` | check |
| `revision` | CharField(20), blank | check: blank unless `make = custom` |
| `mass_g` | DecimalField(8, 1), null | null = not weighed; check `> 0` and `< 100000` |
| `pa_node` | FK `arch.Node`, null, PROTECT, `related_name="part_types"` | the service accepts live PA-layer nodes only (no cross-table check in SQL) |
| `datasheet_url` | CharField(500), blank | one validator in the service (see review S8); DB check: empty or matches `^https://` (a regex, because `startswith` ignores case on SQLite and not on PostgreSQL) |
| `notes` | TextField, blank | ≤ 2000 (form and service) |
| `in_use` | Bool, default True | |
| `not_in_use_note` | CharField(200), blank | checks: `in_use OR trim(note) <> ''` and `NOT in_use OR note = ''` |
| `search_text` | TextField(blank, editable=False) | folded name, manufacturer, revision, category label, spec keys and values, notes, unit labels and serials; written only by the service |
| `seed_key` | CharField(10), null, unique | for idempotent seeding; the format `^i\d+$` is checked by the importer |
| `created_at`, `updated_at`, `updated_by` | | `updated_by` FK user, null, PROTECT |
| `deleted_at`, `deleted_by`, `delete_reason` | | strict soft-delete check (all set together, trimmed reason not blank) |

- **Manager:** `PartType.objects.live()`.
- **Indexes:**
  - a partial unique constraint on `(Lower(name), revision)` where `deleted_at IS NULL`, so two "Cube Orange+" rows can't be created by mistake;
  - no extra indexes: Django already indexes every FK (`pa_node`), and the table holds tens of rows.

### `SpecRow` (owned child, D58 pattern)
- Fields: `part_type` FK PROTECT `related_name="specs"`, `order` (PositiveSmallInteger), `key` (CharField 60, not blank), `value` (CharField 200, blank).
- Unique `(part_type, order)`.
- The service updates it in place by position and removes surplus rows. The rows' history is the `part_type.edit` event (before and after lists). At most 30 rows.

### `Unit`
| Field | Type | Rules |
|---|---|---|
| `part_type` | FK PartType, PROTECT, `related_name="units"` | |
| `label` | CharField(40) | not blank; partial unique `(part_type, Lower(label))` among live units |
| `status` | CharField(12), choices `on_aircraft ground spare ordered faulty retired` | check |
| `serial` | CharField(80), blank | partial unique `(part_type, Lower(serial))` where serial ≠ '' and live |
| `notes` | CharField(500), blank | |
| `cycles` | PositiveIntegerField, null | **Q9**; the service accepts it only for `battery` |
| `seed_key` | CharField(14), null, unique | e.g. `i6#1` |
| timestamps, `updated_by`, soft delete | | as PartType |

- **Index:** none beyond the FK. (A partial `(status, part_type)` index can come with 3b if its queries need it.)

### Images (`PartImage`; `LogImage` if **Q4**)
Both share one abstract base (`core.models.StoredImage`):

| Field | Type | Rules |
|---|---|---|
| `file` | CharField(120), unique | relative path under `MEDIA_ROOT`, e.g. `parts/2026/12/3f9c…e1.webp`; random name, never the uploader's; check regex `^(parts\|log)/\d{4}/\d{2}/[0-9a-f]{32}\.webp$` |
| `thumb` | CharField(120), unique | `…_t.webp`, the same regex with `_t` |
| `width`, `height` | PositiveSmallInteger | of the re-encoded file; for `width`/`height` attributes (CLS 0) |
| `bytes` | PositiveInteger | of the re-encoded file |
| `sha256` | CharField(64) | of the re-encoded file; for the export (§10) and duplicate warnings |
| `alt` | CharField(200), blank | the text alternative; default "Photo 2 of Cube Orange+" |
| `order` | PositiveSmallInteger | |
| `uploaded_by`, `uploaded_at` | | |
| soft delete fields | | a deleted image is not served (404) |

- `PartImage.part_type` and `LogImage.entry` are FKs with PROTECT.
- The image count is capped per owner in the service (**Q3**).
- No `ImageField`: it would open the file with Pillow again on every model validation. The pipeline already checks everything.

### `PartDocument` (Q5, D63)
A datasheet PDF of a part type; several per part.

| Field | Type | Rules |
|---|---|---|
| `part_type` | FK PartType, PROTECT, `related_name="documents"` | |
| `title` | CharField(120) | trimmed, not blank (check) |
| `source` | CharField(10), `official\|compiled` | check; shown as "Official" / "Compiled by the team" |
| `file` | CharField(120), unique | `documents/2026/12/<32 hex>.pdf`; random name; check regex, like the photos |
| `original_name` | CharField(120) | the uploader's file name, sanitised; used only as the download name; not blank (check) |
| `bytes` | PositiveInteger | check `> 0` |
| `sha256` | CharField(64) | check: 64 hex digits |
| `uploaded_by`, `uploaded_at` | | |
| soft delete fields | | the same complete-delete check; a deleted document is not served (404) |

- At most 5 live documents per part, checked by the service under the part's lock (`MAX_DOCUMENTS_PER_PART`).
- The bytes are kept exactly as uploaded: a PDF is not re-encoded. That is why it is only ever downloaded, never shown inline.

### Audit (new `Action` codes; `REASON_REQUIRED` for the deletes)
- **Part types:** `part_type.create`, `part_type.edit` (only the changed fields; specs as before/after lists), `part_type.delete`.
- **Units:**
  - `unit.create`, `unit.edit` (label, serial, notes, cycles), `unit.delete`;
  - `unit.move`: the status change, with an optional reason and `after.category`, read by the 3b part-change check.
- **Images:** `image.add`, `image.delete`. Image events name the owner, and they appear in the part's and the entry's history.
- **Documents:** `document.add`, `document.delete` (reason required). The target is the part type; the payload has the document's id, title, source, size and sha256, not the uploaded file name.
- **Seed:** each seeded part type writes `part_type.create` by the system, with `after.source = "seed"`.

`inventory/audit_display.py` registers describers for these codes, for example:
- "Deniz Koç moved Battery 6S #2 from Spare to On aircraft";
- "… added a photo to Cube Orange+".

### Constants
- `MTOW_G = 4000` in `inventory/services.py`, with a comment that the rulebook value moves to rules data in 3b (§10b).
- `MAX_IMAGES_PER_PART` (**Q3**), `MAX_DOCUMENTS_PER_PART = 5`, `MAX_SPEC_ROWS = 30`. `DOCUMENT_MAX_BYTES` (20 MB) is a setting, next to the photo limits.

## Services (`inventory/services.py`, rule 10; each write is `atomic()`, re-checks the role after `select_for_update`, and calls `audit.record`)

**Part types and units.**
- `create_part_type`, `update_part_type`, `delete_part_type(reason)`.
  - Deleting a part type with live units is refused: "Delete or retire its units first."
- `add_unit`, `update_unit`, `move_unit(status, reason="")`, `delete_unit(reason)`.
- `parse_specs(text) -> [(key, value)]`:
  - one `Key: value` per line, splitting at the first `:`;
  - a line without `:` is an error that names the line;
  - at most 30 rows, keys ≤ 60 and values ≤ 200 characters.
- **Consistency of "in use" and the unit status** (**Q6**, recommended): a unit can't be `on_aircraft` or `ground` while its part type is not in use, and a part type can't be set to "not in use" while it has such units. The error names the units.

**Reads.**
- `to_verify(part) -> ["mass", "datasheet", "manufacturer"]`. "datasheet" is listed only when the part has no link and no live document.
- `mass_budget()`:
  - `total_g` (Decimal), `margin_g`, `units` (on-aircraft live units of live part types);
  - `unweighed` (part types among them with no mass), and `complete` (no unweighed on-aircraft part);
  - while parts are unweighed, the true mass is **at least** the total and the true margin **at most** the computed margin. The page says "Mass: at least 1,840 g" and "Margin: at most 2,160 g", never "at least" on the margin: the 4 kg limit is an elimination rule, so the display is never optimistic;
  - `over` (total > MTOW).
  - One query for the rows; the sum is done in Python with `Decimal`, because SQLite sums decimals as floats.
- `on_aircraft_mass()` is the number 3b will read.
- `component_list()` returns the in-use live part types with their live units, grouped:
  - **On aircraft**: part types with at least one `on_aircraft` unit;
  - **Ground equipment**: part types with at least one `ground` unit and none on the aircraft.
  - Each row has its unit counts by status, the mass per unit, and the mass on the aircraft.
- `components_csv(rows) -> str`:
  - the stdlib `csv` module, UTF-8 with a BOM so Excel opens Turkish text correctly;
  - a cell that starts with `= + - @ \t \r` is prefixed with `'` (formula injection).
- `filter_parts(data)`: category, status (any unit has it), in use, to verify, and `q`.
  - `q` is folded and capped at 100 characters and 8 words, matched with one `contains` per word on `search_text`, as `core.search` does.
- `parts_for_node(node)` and `part_counts_by_node()` feed the PA details card and the diagram's count.

**Documents: `core/documents.py` (Q5, D63).**
- `check_pdf(file)`: the size first (20 MB, before reading), then the first five bytes must be `%PDF-`. The file name and the browser's content type are ignored. The sha256 is computed in chunks; the file is never read into memory whole.
- `clean_file_name(name)`: the last path part only; control, format (e.g. right-to-left override) and reserved characters removed; at most 120 characters; always one `.pdf` at the end; "datasheet.pdf" when nothing is left.
- `core/files.py` holds what photos and documents share: random names, writing under `MEDIA_ROOT`, and deleting the written files when the block that saves their rows fails.
- `add_document(part, file, title, source)` and `delete_document(part, document, reason)` in `inventory/services.py`: member or admin; lock the part, check the cap, write the row and its audit event. A document is looked up by its part.

**Images: `core/images.py` (also used by the log if Q4).**
`process_upload(file) -> ProcessedImage | raises ValidationError`:
1. **Size before reading:** reject when `file.size > 15 MB` (`IMAGE_MAX_BYTES`), and a request whose files total more than 40 MB (`IMAGE_MAX_REQUEST_BYTES`). Files over 2.5 MB spool to `FILE_UPLOAD_TEMP_DIR = var/tmp/` (private). `DATA_UPLOAD_MAX_NUMBER_FILES = 6` caps one request. Files are processed one at a time.
2. **Type from the bytes:**
   - `Image.open(file, formats=["JPEG", "PNG", "WEBP"])`, so no other decoder is loaded. Anything else is refused, including SVG, GIF, HEIC, TIFF, BMP and PDF.
   - Inside `warnings.catch_warnings()`, `DecompressionBombWarning` becomes an error (not a global setting), and `img.size` is checked right after `open`: at most 25 MP (`IMAGE_MAX_PIXELS`).
   - An animated image is refused when `getattr(img, "n_frames", 1) > 1`, which covers animated WEBP and APNG ("Use a still photo.").
   - Then `img.verify()`, reopen, `img.load()`. A truncated or corrupt file gives the same friendly error.
3. **Orientation, colour, then strip:** `ImageOps.exif_transpose` applies the camera rotation. An embedded ICC profile is converted to sRGB with `ImageCms` (Display P3 phone photos keep their colour). Modes P, L, LA, CMYK and I;16 are converted explicitly to `RGB`, or `RGBA` when there is alpha. The pixels then go into a **new** image (`Image.new` + `paste`), never `copy()`, so no EXIF, GPS, XMP, ICC, PNG text or comments survive.
4. **Resize:** `thumbnail((1600, 1600), LANCZOS)` for the image and `(400, 400)` for the thumbnail. Never upscaled.
5. **Encode** (**Q2**, recommended WebP quality 80, `method=4`, with no `exif=`, `icc_profile=` or `pnginfo=` arguments). Width, height, byte size and sha256 are computed in memory.
6. **Write:**
   - to `MEDIA_ROOT/<kind>/<yyyy>/<mm>/<token_hex(16)>.webp` and `…_t.webp`, through Django's `default_storage` with `FileSystemStorage`;
   - the directories are created as needed; the names are random, so a name never collides with or traverses another;
   - all files of a request are processed in memory first, with no lock held. Then `atomic()` locks the owner (`select_for_update`), checks the photo cap, writes the files and the rows in a `try`, and deletes every written path in the `except` (Django has no on-rollback hook);
   - `FILE_UPLOAD_PERMISSIONS = 0o640`, `FILE_UPLOAD_DIRECTORY_PERMISSIONS = 0o750`.
7. **Rejection:** an image Pillow cannot decode gets "This file is not a photo we can read (use JPEG, PNG or WebP)". The error message never echoes the file name or Pillow's message.

**Storage, local and on the server.**
- **Local:** `MEDIA_ROOT = env("MEDIA_ROOT", default=VAR_DIR / "media")`. `var/` is already git-ignored. Nothing is ever under `static/`.
- **Serving:** no `MEDIA_URL` route serves files directly. A view `GET /media/<kind>/<int:pk>/<size>/` (`kind` a converter for `part|log`, `size` for `full|thumb`):
  - `role_required(Role.VIEWER)`, so unapproved and inactive accounts are refused;
  - looks the row up by id; a deleted or unknown row, or a soft-deleted owner (part or entry), gives 404;
  - resolves the stored path with `safe_join(MEDIA_ROOT, …)` and checks it stays under `MEDIA_ROOT`;
  - returns a `FileResponse` with `Content-Type: image/webp`, `X-Content-Type-Options: nosniff`, `Content-Disposition: inline`, `Cache-Control: private, no-cache`, `Vary: Cookie` and an `ETag` from the sha256, wrapped in `condition(etag_func=…)` for 304s.
  - The path is never taken from the URL. Every viewer may see every photo (no per-owner check, by design).
- **Downloading a document:** `GET /inventory/documents/<int:pk>/`, a view of its own:
  - `role_required(Role.VIEWER)`, by id; 404 when the document or its part is deleted or unknown;
  - `safe_join` as above; the path never comes from the URL;
  - always `Content-Disposition: attachment` with the sanitised name (Django encodes it), `Content-Type: application/pdf`, `X-Content-Type-Options: nosniff`, `Cache-Control: private, no-cache`, `Vary: Cookie`;
  - `Content-Security-Policy: sandbox; default-src 'none'`, in case a program shows it anyway;
  - no ETag and no 304, so a deleted document can never be confirmed from a cache;
  - a live row whose file is missing on disk gives 404 and an error in the log;
  - never inline, never from a public URL. There is no switch for either.
- **Server (Milestone 7):**
  - `MEDIA_ROOT` points outside the code checkout (e.g. `/srv/uav-hub/media`), is owned by the app user and is not world-readable;
  - with `MEDIA_ACCEL_REDIRECT=/protected-media/` set, the view answers with `X-Accel-Redirect` and nginx serves the bytes from an `internal` location (`alias` with a trailing slash, no autoindex, no public `/media/`); Django still sets the content type and the disposition. nginx keeps only a few of Django's headers on such a redirect, so nosniff, the sandbox policy, `Vary` and the site-wide security headers are repeated in the `internal` location, and the final headers are checked with `curl -I`;
  - nginx `client_max_body_size 40m`. Required before the site is reachable from outside: Django receives a whole request body before it checks who sent it;
  - watch the disk: files of deleted photos and documents stay (rule 4);
  - `backup` (§11 S) copies `MEDIA_ROOT`.
  - README and `docs/DEPLOY.md` get a paragraph on this.

## Authorization (rule 5; `role_required` outermost, then `require_POST`, then the service re-checks)

| Action | viewer | member | admin |
|---|---|---|---|
| Read the inventory, part pages, component list, photos, the CSV; download documents | ✓ | ✓ | ✓ |
| Add or edit part types and units, move units, upload photos and documents | – | ✓ | ✓ |
| Delete a part type, unit, photo or document (soft, with a reason) | – | **Q7** (recommended ✓) | ✓ |
| Restore, hard-delete (management commands, audited) | – | – | superuser on the command line |

Tests, one per changing view:
- anonymous → sign-in;
- viewer → 403;
- member → OK, with the events the action added (D38);
- GET → 405;
- CSRF enforced;
- forged fields (`search_text`, `seed_key`, `updated_by`, a unit id of **another** part type in the URL) are ignored or give 404;
- a deleted part's URLs give 404.

For media: anonymous → sign-in, never the bytes; a deleted image → 404; a path-traversal attempt is not routable.

## Pages (DESIGN.md: tokens only, desktop and phone, light and dark; §9 checklist per page)

1. **Inventory `/inventory/`.**
   - **Title block:** part types, units, to verify, mass on the aircraft.
   - **Mass budget panel (new component `.massbar`):**
     - a horizontal bar of on-aircraft mass against 4000 g, with a tick at 100 %;
     - the fill is neutral ink while under the limit and `--fail` when over, always with the numbers in words: "1,840 g of 4,000 g · margin 2,160 g" when every on-aircraft part is weighed, else "Mass: at least 1,840 g of 4,000 g · Margin: at most 2,160 g";
     - below it, "Not weighed yet: …" with links;
     - a hint: "The 4 kg limit includes the payloads. Add each payload item as a part with an On aircraft unit, or it is not counted."
   - **Filters** (`form.filters[data-auto]`, the Activity/log pattern): search, category, unit status, in use, "To verify only". On a phone they sit behind the Filters button.
   - **Part cards (new component `.part`):**
     - category tag, name, manufacturer · mass, the first photo's thumbnail (400 px, `width`/`height` set, `loading="lazy"` after the first row);
     - the **To verify** badge (`.badge.pending`, the outlined neutral pill, text "To verify: mass, datasheet"; no new colour);
     - a unit summary ("2 on aircraft · 1 spare") and, when there are any, a small document count ("2 documents");
     - a part that is not in use is shown greyed (muted ink), with its note.
     - Grid: `repeat(auto-fill, minmax(18rem, 1fr))` on desktop, one column on a phone.
   - **Empty states:** no parts yet (with "Add the first part"), and no parts for these filters.
   - **Actions:** a primary **Add part** button for members. The phone FAB stays "New entry" (the log is the daily action).
2. **Part page `/inventory/<id>/`.**
   - **Header:** category tag, name, Own design · Rev, the To verify badge, Edit, Delete (a disclosure with a reason).
   - **Photo gallery (new component `.gallery`):** thumbnails link to the full image (no lightbox JS). "Add photos" is a `<input type="file" accept="image/jpeg,image/png,image/webp" multiple>` with a hint (sizes and formats). Each photo has a Delete disclosure.
   - **Facts (`dl.facts`):** manufacturer, mass per unit, PA node chip, datasheet (`rel="noopener noreferrer"`, opens in a new tab, marked as an external link), in use, notes.
   - **Specs:** a `.tbl` of key and value.
   - **Documents:** a list with the title, Official or Compiled by the team, the size and a **Download** link; an **Add document** form (title, source, a PDF file field with a hint: "PDF, up to 20 MB"); a Delete disclosure with a reason. Targets are 44 px on the phone. Existing components and tokens only.
   - **Units (new component `.unit-row`):**
     - each row has the label, serial, status and notes;
     - a **Move** form (a status select and an optional reason, 44 px controls; a no-JS submit button);
     - an Edit and a Delete disclosure (with errors in their own form, D55);
     - an **Add unit** form (label pre-filled with the next `#n`).
     - On a phone each unit is a block: label and status on one line, then the move form.
   - **History:** the part's and its units' audit events (the timeline component, nested), as on the person page.
3. **Add and edit `/inventory/new/`, `/inventory/<id>/edit/`.**
   - One `.lf` form: category, name, make/buy, revision (shown for Own design), manufacturer, mass in g (`inputmode="decimal"`, "1,5" accepted), PA node (live PA nodes), datasheet link (`type="url"`), specs (a textarea of `Key: value` lines, as in the prototype; errors name the line), notes, in use with its note, photos (on New).
   - Status 400 with the input kept on errors.
   - The phone flow: category → name → Save.
4. **Component list `/inventory/components/`.**
   - Two sections, **On aircraft** and **Ground equipment**: a `.tbl` of category, part, manufacturer, units (by status), mass per unit, and mass on the aircraft. On a phone, labelled blocks (the existing pattern).
   - Totals row. A **Download CSV** link (`/inventory/components.csv`).
5. **Architecture (PA layer).**
   - The details card gains **Parts** ("2 part types": a list linking to the part pages).
   - The SA extras' TPM "Current" cell for take-off mass shows the on-aircraft mass in kg and its margin, with the same "at least / at most" wording (**Q8**).
   - The row is found by a constant, `TAKEOFF_MASS_TPM = "Take-off mass (loaded)"` (the key the importer gives the row). A test reads `data/model.json` and fails when no TPM has that key, so a rename cannot break it silently; another test checks that the cell shows the value.
   - Other "Current" cells stay "–".
6. **Search.** A **Parts** group: name, then "Battery · CubePilot · 2 units".
7. **Log (Q4).** The entry form's photo slot becomes "Add photos" (up to 6), and the open entry shows the gallery.

**New components for DESIGN.md §5** (in the same commits as the pages): mass budget bar, part card, photo gallery and upload field, unit row. **No new tokens.** Over the limit uses `--fail`. Greyed parts use `--muted`.

**Budget:** no new JS file is needed. Photo upload is a plain form post. The `.massbar` is CSS with a `--w` custom property set in a style attribute, as `.moe .bar` already is.

## Steps (one commit each; before each: `ruff check`, `ruff format --check`, `pytest`, the affected snapshots, `manage.py check`, `makemigrations --check`)

1. **Pillow at runtime and the image pipeline.**
   - Move `pillow==13.0.0` to `requirements.txt` (**Q1**).
   - Settings: `MEDIA_ROOT`, `IMAGE_MAX_BYTES`, `IMAGE_MAX_REQUEST_BYTES`, `IMAGE_MAX_PIXELS`, `DATA_UPLOAD_MAX_NUMBER_FILES`, `FILE_UPLOAD_TEMP_DIR`, the upload permissions.
   - `core/images.py` with tests:
     - a JPEG with GPS EXIF comes out without EXIF;
     - EXIF orientation is applied;
     - 4000×3000 becomes 1600×1200 with a 400×300 thumbnail;
     - PNG with alpha;
     - refused: GIF, SVG text, a PDF renamed `.jpg`, a truncated JPEG, a 16 MB file (before any decode), a pixel bomb (a PNG declaring 30 000 × 30 000), an animated WEBP, an APNG;
     - the output has no `exif`, `icc_profile` or `xmp` and no GPS, for JPEG, PNG and WEBP input; a Display P3 JPEG comes out in sRGB;
     - random names;
     - rollback removes the files.
2. **The `inventory` app: models, migrations, audit codes, services, describers, read-only admin.** Includes `PartDocument`, `core/documents.py` and the document services (D63).
   - Tests: every constraint, the services (permissions, events, the spec parser, the in-use consistency, the mass budget arithmetic in Decimal, the component grouping, the CSV with injection cases and a BOM, the search folding); for documents: a renamed non-PDF, an oversize file, the per-part limit, the name sanitising, the events, the cleanup on failure, and the to-verify rule.
   - Before the commit: the migration review, every constraint checked on a real PostgreSQL, and the security review of the PDF upload and download rules.
3. **`import_seed` inventory.** Create-only by `seed_key`, everything validated first (unknown PA node, category or status aborts and writes nothing), with the D44 mapping; the 8 checked parts (D64). `later` becomes empty. Tests: idempotent rerun; an edited part is not overwritten.
4. **The media view, the document download and `sweep_media`.** Viewer and up, by id, the headers and 304, 404 for a deleted row or owner. `sweep_media` covers photos and documents. Tests: the headers (attachment, type, nosniff, cache) and the 404s of the download, for each role.
5. **The inventory list:** filters, the mass budget, cards (with the document count), and the search group. Tests and snapshots.
6. **The part page:** units, move, add, edit, delete, photo upload and delete, document upload, download and delete, history. The add/edit form. Tests, including the full permission matrix, and snapshots.
7. **The component list and CSV;** the PA details card and the TPM current value. Tests and snapshots (`architecture` PA baselines change).
8. **(Q4) Photos on log entries.** `LogImage`, the form slot and the gallery. Tests and snapshots.
9. **Visual scene and the full design QA loop:**
   - scene parts: a battery with three units in mixed statuses, a not-in-use part, an over-limit variant for the bar, and photos generated by Pillow in the fixture;
   - pages `inventory`, `inventory-filtered`, `inventory-part`, `inventory-new`, `components`, plus `architecture-pa`;
   - the QA loop (critique, Impeccable audit and polish, guidelines, Lighthouse, trace, budget), with the report in `docs/design/qa/`;
   - DESIGN.md components; README (media, seed); DECISIONS; SPEC §12 M5 marked done.

## Verification

- A fresh database:
  1. `migrate`, then `import_model`, then `import_seed` twice (the second run adds nothing);
  2. `runserver`.
- In the browser:
  - add a part on a phone and take a photo;
  - check that the stored file has no EXIF (`exiftool` or Pillow);
  - move a unit to On aircraft and watch the mass bar, the TPM and the PA card;
  - download the CSV and open it in Excel with Turkish text;
  - sign out and open a photo URL: you are sent to sign-in.

## Review findings (schema-reviewer, security-reviewer) and how the plan changes

These override the sections above where they differ; the body above already carries the inline ones (marked ✓). The full reports go in `docs/plans/milestone-5-review.md` after approval.

**Schema: accepted**
1. ✓ **Mass sum in Python** with `Decimal`, not SQL `Sum` (SQLite sums as float). A test pins `0.1 × 3`.
2. ✓ **No on-rollback hook:** files are deleted in an `except` around the DB work. A test forces `audit.record` to fail and checks that no file is left.
3. **Image table constraints** on the abstract base, with `%(app_label)s_%(class)s_…` names:
   - the strict soft-delete check;
   - `width` and `height` between 1 and 1600, `bytes > 0`, `Length(sha256) = 64`;
   - unique `file` and `thumb` ✓;
   - `(owner, order)` unique only among live rows.
4. **Unit history complete for the 3b part-change check.**
   - `unit.move`: `before={status}`, `after={status, category, part_type_id, part_name, label}`. A move to the same status writes nothing.
   - `unit.create` and `unit.delete` carry the same fields with the status. They are not doubled by a `unit.move`.
   - Seeded units get a system `unit.create` with `source: "seed"`.
5. **Image events target the owner** (the PartType or the LogEntry), with `{image_id, sha256, alt}` in the payload, so the existing `(target_type, target_id, at)` index serves the part's history.
6. **Lock order:** `add_unit`, `update_unit`, `move_unit` and `update_part_type` lock the **PartType** row first, then the unit, so the Q6 rule holds under concurrency. Spare, ordered, faulty and retired units are allowed on a part that is not in use.
7. ✓ The datasheet check uses a regex (changed in step 2: `startswith` becomes `LIKE`, which ignores case on SQLite only). The service lowercases the scheme first, and a test uses `HTTPS://`.
8. ✓ No redundant indexes.
9. **One `rebuild_search_text(part)`** runs in the same transaction for every part, unit or spec write. A deleted unit's serial is no longer found. ✓ `TextField(blank, editable=False)`.
10. **The seed looks up `seed_key` among all rows**, deleted ones too, and skips existing ones. `mass: ""` becomes NULL; `rev` becomes `revision` and `kind` becomes `make`. A unit's key is the part key plus its label (`i6#1`).
11. ✓ The "not in use" note has the converse check, and the service clears the note when a part goes back into use.
12. **Unique races:** the service validates first, then catches `IntegrityError` and turns it into the same field error. ✓ Serial uniqueness ignores case.
13. ✓ While parts are unweighed: "Mass: at least …" and "Margin: at most …" (corrected by Tunay: the bound on the margin is an upper bound). A test checks the wording both ways.
14. ✓ The `seed_key` format is checked by the importer, not by a database check.
17. **Category change away from battery** is refused while a unit has a cycle count ("Clear the cycle counts first").
18. **Query counts:** the list, the part page and the component list each use `prefetch_related` for live units, specs and the first live image. `part_counts_by_node()` is one `GROUP BY`. Each page gets an `assertNumQueries` test.
19. **The PA link:** NULL means "not linked to a PA node yet". A retired node stays linked; the part page shows it as "(retired)", and the diagram does not show retired nodes.

**Schema: not taken**
- 15 (`created_by`): the `part_type.create` event already names the creator, and the history shows it.
- 16 (a reverse soft-delete check): LogEntry has the same gap. It would be added to both in one later migration, not in M5.
- 20 needs no change; `makemigrations --check` already runs before every commit.

**Security: accepted**
1. ✓ **Rollback cleanup:** files are processed in memory, then written under the lock, then deleted on failure. A management command `sweep_media` lists orphans (a file with no row, a row with no file) and removes orphan files only with `--delete`, audited. **Soft-deleted photos:** they do not count against the cap. Their files stay until an admin runs the hard-delete command (rule 4), which removes the files too.
2. ✓ **Bombs:** `formats=[…]`, the warning raised as an error in a local `catch_warnings`, a 25 MP limit checked right after `open`, `n_frames`. Tests: an oversized PNG header, APNG, animated WEBP.
3. ✓ **Request limits:** 40 MB per request, 6 files, processed one by one; nginx `client_max_body_size` in the M7 notes; the photo cap is checked inside the locked transaction.
4. ✓ **Strip and colour:** a new image, never `copy()`; ICC to sRGB with `ImageCms` (bundled in Pillow's wheels); explicit modes. Tests check that the output has no `exif`, `icc_profile` or `xmp` in `info` and no GPS tags, for each of JPEG, PNG and WEBP input.
5. ✓ **Media view:** `role_required(VIEWER)`, the `part|log` converter, 404 for a deleted owner, `no-cache` with an ETag and 304s, `Vary: Cookie`, `safe_join`, the path regex, and the nginx details for M7. No per-owner check, by design.
6. ✓ **Permissions:** 0640 files, 0750 directories, a private `FILE_UPLOAD_TEMP_DIR`.
7. **CSV:** the `'` prefix applies to text cells only (numbers stay numbers), and also when a space, tab or newline comes before the trigger character. The response is `text/csv; charset=utf-8` with a fixed name, `components-YYYY-MM-DD.csv`. Every text field goes through the one writer, and the M6 export reuses it.
8. **Datasheet link:** one validator (`urlparse`): https, a host, no user:password, no whitespace or control characters, at most 500 characters. Used by the form, the service and the importer. The page shows the host ("Datasheet · cubepilot.org ↗") with `target="_blank" rel="noopener noreferrer"`. The server never fetches the URL.
9. **Lookups by parent inside the service:** for example `Unit.objects.live().get(pk=unit_id, part_type_id=part.pk)`, and the same for images. Tests use a unit and an image of another part. Forms list their fields explicitly; services take named parameters. Server-set fields (`search_text`, `seed_key`, `updated_by`, `deleted_*`, `sha256`, `file`, `thumb`) are never form fields. `pa_node` is a choice over live PA nodes, re-checked in the service.
10. **Filters:** a GET form validates category, status and the yes/no filters; `q` is capped at 100 characters before folding. Invalid values never cause a 500.
11. **Seed:** every row goes through the same validators as the service (datasheet, mass range, spec limits, codes, a live PA node). All errors are collected before anything is written, in one `atomic()`; the actor is the system.
12. Alt text is capped at 200 in the form. File names and Pillow's error text never reach the audit trail, the logs or the page. A test checks that a 16 MB file is refused before any decode. `DATA_UPLOAD_MAX_NUMBER_FILES` exists in Django 5.2 (checked: default 100).

**Security: not taken (or later)**
- **A per-user upload rate limit (part of 3).** As in Milestone 4, the app-wide write rate limit is Milestone 7 (SPEC §12). Until then the limits above bound one request: 6 files, 40 MB, 25 MP each, processed one at a time. The only users are 8 signed-in, approved team members.
- **Duplicate-photo warning:** not built in this milestone. The sha256 is stored, so it can come later.

## Questions for Tunay (recommendation first)

- **Q1 Dependency.** Move **Pillow 13.0.0** (already pinned for the snapshot tests) to the runtime `requirements.txt`. Rule 7 needs it. Nothing else is added. *(A: yes. B: another library; there isn't a sensible one.)*
- **Q2 Stored format.**
  - **A (recommended):** WebP, quality 80. It is about 30 % smaller than JPEG at the same look, keeps alpha, and every browser the team uses shows it.
  - **B:** JPEG, quality 80, with alpha flattened on white.
  - **C:** JPEG for photos and WebP only when there is alpha.
- **Q3 Photos per part type.** **A: 6** (the same as log entries). **B: 3** (the prototype). **C: 10.**
- **Q4 Log entry photos in this milestone.** **A (recommended): yes.** The pipeline and the slot are ready, and it is one small step. **B:** later.
- **Q5 Datasheet PDF upload (§8 S).**
  - **A (recommended):** later (Milestone 6 or 8). A link covers the datasheets the team has, and PDFs need their own checks (no re-encode is possible, a PDF can carry scripts, and they are served as an attachment).
  - **B:** now, stored privately and served as `Content-Disposition: attachment` only.
- **Q6 "In use" vs unit status.**
  - **A (recommended):** refuse On aircraft or Ground units on a part that is not in use, and refuse "not in use" while such units exist.
  - **B:** allow it and show a warning.
  - **C:** moving a unit to On aircraft or Ground sets "in use" by itself (audited).
- **Q7 Who deletes (soft, with a reason).** **A (recommended):** members and admins, as for log entries; the reason and the audit make it traceable. **B:** admins only.
- **Q8 TPM "Current".**
  - **A (recommended):** compute only "Take-off mass (loaded)", in kg with the margin. Code maps it by the TPM's key (`"Take-off mass (loaded)"`, the key the importer gives it). "Payload fraction" stays "–" until a payload is defined.
  - **B:** also add a "payload" mark on part types now, so the payload fraction can be computed.
- **Q9 Battery cycle counter (S).** **A (recommended):** yes, an optional number on battery units, edited with the unit. **B:** later.
- **Q10 HEIC from iPhones.** **A (recommended):** no extra dependency. iOS converts to JPEG when a photo is picked in a web form; a raw HEIC is refused with "Use JPEG, PNG or WebP". **B:** add `pillow-heif`.

## Decisions (Tunay, 2026-12-08)

- **Q1–Q10:** the recommended answers.
  - Pillow 13.0.0 moves into `requirements.txt`.
  - Photos are stored as WebP, quality 80.
  - Up to 6 photos per part; log entry photos are in this milestone.
  - Datasheet PDFs come later. *(Changed on 2026-12-27, see below.)*
  - "In use" vs unit status: refuse.
  - Members and admins delete, with a reason.
  - The TPM shows take-off mass only.
  - Battery cycle counter: yes.
  - No HEIC dependency.
- **Corrections:**
  1. While parts are unweighed, the page says "Mass: at least Y g" and "Margin: at most X g", never "at least" on the margin. A test checks the wording. The 4 kg limit is an elimination rule, so the display is never optimistic.
  2. The hint under the mass bar says payload items must be added as parts with On aircraft units to be counted, because the 4 kg limit includes the payloads.
  3. The TPM row is matched by a constant key, and a test fails if `data/model.json` loses the "Take-off mass (loaded)" row.

## Changes (Tunay, 2026-12-27)

- **Q5 is now B, yes:** datasheet PDFs are uploaded and downloaded in the app, and the link field stays (D63). The tables and services are in step 2, serving in step 4, the pages in steps 5 and 6.
- **The seed's inventory** holds the parts as checked on the real items (D64): 8 part types, 10 units, no masses.

Step 1 is done (2026-12-08), step 2 on 2026-12-27 (reviews in `milestone-5-review.md`). Steps 3 to 9 are done (2026-12-28; design QA in `docs/design/qa/2026-12-28-milestone-5.md`). Left: Tunay's review in the browser.
