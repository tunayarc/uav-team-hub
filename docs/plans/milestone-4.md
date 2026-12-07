# Milestone 4: project log and test analysis (SPEC §6, §7, §10e; first item from the M3 QA)

Status: **approved** by the product owner on 2026-12-07, with the review changes and the answers below ("Decisions"). Not started.

## Context

The Project log, New entry and Test analysis pages are placeholders today (`core/views.py:27-76`). The capability-to-node map is already imported (D54), but `arch.services.latest_capability_results` still returns `{}`, so no node can reach "done" yet. Milestone 4 adds the following:
- the log itself: entries with capability results, typed measurements and free rows;
- the quick New entry flow;
- the list, with filters, search and the "This week" cards;
- the capability status panel;
- the test analysis, with the team's "verified" rule;
- the seed's 7 entries.

Before any log form, it fixes the Milestone 3 QA finding (`docs/design/qa/2026-12-06-architecture.md:52`, WCAG 3.3.1): a form that fails after a redirect shows its message at the top of the page, while the page lands at the form.

What the prototype and the data fix (from `docs/prototype/index.html`, `data/seed_state.json`):
- **Entry types:** `test decision issue change analysis`.
- **Results:** `success | partial | failed`, per capability.
- **Order:** the latest result is ordered by entry date, then creation order.
- **Statistics:**
  - the success rate counts partials as attempts but not as successes;
  - the streak counts successes backwards from the latest attempt, and a partial or a failure ends it;
  - first success is the date of the first success, and last attempt the date of the latest attempt.
- **Language:** "tr" when the title and text hold any of `çğıöşüÇĞİÖŞÜ`, or one of 20 common Turkish words.
- **Seed log:** 7 entries (l1–l7), every one with an empty `res` and `cfg`.
  - Authors: "Claude (from chat)" and "Tunay (via Claude)".
  - Links (`ref`): `mis`, `oa10`, `F1`, or empty.
  - Language: `lang` is given, and l7 stays `en` although it contains "İHA".
- **Not in the prototype:** the author, language, capability and date filters, the "This week" cards, measurements and the verified rule. SPEC and DESIGN define them.

Nothing touches existing rows. There are new tables, one `AlterField` on `auditevent.action` choices, and one data migration that **creates** the six measurement types in the new table.

## Step 1: form errors where the form is (the first M4 item)

**Rule.**
- A form on its own page (the log form, the calendar add/edit form) re-renders with status 400 and keeps what was typed. This is the existing calendar pattern.
- A small form inside a list page has its error carried through the redirect and shown **inside that form**:
  - rail untick, delete and add-step;
  - node and interface owner;
  - Team approve, role, subteam, deactivate and reactivate;
  - calendar delete.

**Mechanism (`core/formerrors.py`, no new dependency).**
- **Storing the error.** `flash_form_error(request, anchor, form_or_exc)` stores the form's field and non-field errors in the messages framework, tagged `form:<anchor>`.
- **Reading it back.** A context processor splits the messages:
  - page messages stay in the top `.msgs`;
  - form messages go into a dict keyed by anchor.
- **Rendering.** `{% form_errors "item-12" %}` renders `<p class="ferr" id="err-item-12" role="alert">` inside the form. It marks the named field with `aria-invalid="true"` and `aria-describedby`, and renders the field from a small include.
- **The redirect.** It goes to the form's own anchor:
  - `accounts` `_run` now goes to `team#user-<pk>` instead of `team`;
  - a failed calendar edit or delete goes to `#date-<pk>`.
  - Disclosures (`<details>`) that hold an error render `open`.
- **Focus.**
  - With JS, `site.js` focuses the first `[aria-invalid=true]` field inside the `:target` on load. A screen reader reads the label and then the error through `aria-describedby`.
  - Without JS, the anchor still lands on the form, and the error is the first thing in it.
- **Fetch swaps.** The arch tick and owner forms swap the fragment that contains the form, so the error is swapped in with it.

**Tests.**
- For each converted view:
  - a failed POST, followed, renders the error inside the form's container and not in the top `.msgs`;
  - the field has `aria-invalid` and `aria-describedby`;
  - the redirect URL ends with the form's anchor.
- A Playwright check on the rail untick: after a server-side failure (an empty reason forced by removing `required`), `document.activeElement` is the reason field and the error is in the viewport.

**Docs.** DESIGN.md §5 "Form" gains the rule, and §7.3 links to it. New decision D55.

## Step 2: data model (new app `logbook`, URL `/log/`)

`logbook` avoids a top-level package named `log`. One app holds the log and the test analysis, because the analysis is computed from the log.

**`MeasurementType`** (SPEC §10e, a registry):
- Fields:
  - `code` (slug, unique, not blank, **immutable after creation**: rule checks will refer to it);
  - `label`;
  - `unit`;
  - `order`;
  - `retired_at` (retired types can't be chosen for new rows, and old rows keep them).
- A data migration creates the first six:
  - `setup_time` (s), `failsafe_reaction` (s), `lap_time` (s);
  - `drop_error_2x2` (m), `drop_error_4x4` (m);
  - `takeoff_mass` (g).
- Admins add, edit (label, unit, order) and retire types in a **Measurement types** panel on the Test analysis page. Every change is audited. The Django admin stays read-only, as for every other table.

**`LogEntry`**:
- **What happened:**
  - `date` (DateField, the day of the event, editable);
  - `type` (choices, check constraint);
  - `title` (≤ 200, trimmed, not blank);
  - `text` (Markdown source, blank allowed, ≤ 20 000 by the form);
  - `configuration` (≤ 200, blank).
- **Model element:** `node` FK Node, null, PROTECT, `related_name="log_entries"`. The form offers live, non-container nodes, as the prototype does.
- **Language:** `lang` (`tr|en`, check constraint) and `lang_manual` (bool: the author chose it; otherwise it is detected again on each save).
- **Subteam:** `subteam` (from `TEAM_SUBTEAMS`, blank; **Q2**).
- **Flight:** `is_flight` (bool; only on a test entry, with a check constraint; **Q3**).
- **Author:**
  - `author` FK User, null, PROTECT, `related_name="+"`. It is null only for seeded entries.
  - `author_label` holds the seed's text (D8).
  - Check constraint: the author is set, or `author_label` is not blank.
- **Search:** `search_text`, the folded title, text and configuration, computed by the service.
- **Seed:** `seed_key` (e.g. `l1`), unique and nullable, for an idempotent seed import.
- **Timestamps:** `created_at` and `updated_at`.
- **Soft delete:** `deleted_at`, `deleted_by`, `delete_reason`. The check is the stricter Item variant: when deleted, `deleted_by` is set and the trimmed reason is not blank.
- **Lookup:** `LogEntry.objects.live()`.
- **Indexes:** a partial index on live entries `(date, id)`, plus indexes on `(type, date)` and on `author`.

**Children of an entry.** Each child is replaced as a whole by the service when the entry is saved.
- **`CapabilityResult`:**
  - fields: `entry` FK (PROTECT, `related_name="results"`), `capability` FK `arch.Capability` (PROTECT), `result` (`success|partial|failed`, check);
  - unique `(entry, capability)`.
- **`Measurement`:**
  - fields: `entry`, `type` FK MeasurementType (PROTECT), `value` (Decimal: max_digits 12, decimal_places 3), `order`;
  - **not** unique per type, because one flight can log several `lap_time`s.
- **`InfoRow`:** `entry`, `key` (≤ 60, not blank), `value` (≤ 200, text), `unit` (≤ 20, blank), `order`. These rows are information only: nothing computes with them (D47).
- **Which entries carry results and measurements:** only test entries (**Q3**). The service and the form enforce this, and a test covers it.

**`TestRules`:**
- A single row, `verified_streak` (PositiveSmallInteger, default 3, check 1–20).
- Changed by admins on the Test analysis page, and audited.

**Images (Milestone 5):**
- There is no table yet. `LogImage(entry, …)` arrives with the image pipeline.
- The entry template already has an empty `logbook/_images.html` include at the place the gallery goes. The form has a matching empty `{% block photos %}` slot. Neither renders anything now.

## Step 3: services (`logbook/services.py`; every function takes the actor and runs in `atomic()` with `audit.record`)

**Writing entries.**
- **`create_entry(actor, data, results, measurements, info, *, request)`:**
  - member+ only;
  - it detects the language unless `lang_manual`;
  - it computes `search_text`;
  - it writes `log.create` with a snapshot.
- **`update_entry(actor, pk, data, …, reason)`:**
  - The author (still member+) may edit their own entry. An admin may edit any entry, with a **reason required when the actor is not the author** (seeded entries have no author, so admins only).
  - It locks the row with `select_for_update`.
  - It records only the changed fields, results and measurements as human lists, as `log.edit`. An unchanged form records nothing.
- **`delete_entry(actor, pk, reason)`:** by the author or an admin. Soft delete; reason required (`log.delete` in `REASON_REQUIRED`).

**Defaults and helpers.**
- **`entry_defaults(user, *, type=None, node=None, capability=None)`** fills the New entry form:
  - date: today, local;
  - type: the context's type, else the user's last-used type, else `test`;
  - subteam: the user's;
  - configuration: the user's last test entry's configuration;
  - node: from the context;
  - capability: pre-selected when the context names one.
- **`detect_language(text)`** goes in `core/text.py`: the prototype's characters and words, Unicode word boundaries, and a test.

**Measurement types and rules.**
- `add_measurement_type`, `edit_measurement_type` and `retire_measurement_type` (admin; `measurement_type.*`).
- `set_verified_streak` (admin; `analysis.rule_change`).

**Reading.**
- **`latest_capability_results(keys)`** moves here from `arch/services.py`, which keeps a thin lazy wrapper:
  - one query over results on live entries, ordered by `entry.date` and then `entry.pk` descending;
  - the first result per capability wins.
  - From then on `node_progress` counts real results, which is the M4 promise of D54.
- **`capability_stats()`** returns one row per live capability:
  - attempts, successes, partials and failures;
  - rate (successes ÷ attempts; "–" with none);
  - streak;
  - first success and last attempt;
  - verified (streak ≥ N);
  - the latest result, with its entry.
  - It reads every result in one query and computes in Python. The 10 capabilities and a few hundred results make that cheap.
- **`this_week(today)`** covers the local week, Monday to Sunday:
  - test entries;
  - results passed, partial and failed;
  - the fifth card (**Q4**).
- **`filter_entries(params)`** filters by type, author (a person, or "Imported" for seeded entries), language, capability and date range. The words in `q` are matched against the folded `search_text`, one `contains` per word, as `core.search._matching` does.

**Audit and search.**
- **New `Action` codes** (one migration):
  - `log.create`, `log.edit`, `log.delete`;
  - `measurement_type.create`, `measurement_type.edit`, `measurement_type.retire`;
  - `analysis.rule_change`.
- `logbook/audit_display.py` registers a describer, changes and phrases for each. Examples:
  - "Tunay Arıcı logged *Failsafe bench test*" (tag Log);
  - "… edited …".
- **Search:** a new **Log entries** group in `core/search.py`, over live entries only. Its detail line reads "Test · 5 Dec · Tunay Arıcı".

## Step 4: Markdown (SPEC §6 S; dependency **Q1**)

- A `|markdown` template filter renders the text on display and never stores HTML.
  1. **markdown-it-py** parses it in CommonMark mode with `html: False`, so raw HTML in the source is escaped. Tables and strikethrough are on.
  2. **nh3** sanitises the result with an allowlist:
     - `p br strong em del code pre blockquote ul ol li hr table thead tbody tr th td a h3 h4 h5 h6`;
     - links only `http`, `https` and `mailto`, with `rel="noopener noreferrer nofollow"`;
     - **no `img`**: pictures come through the Milestone 5 pipeline, never as a remote request.
  3. Headings shift down three levels (`#` → h4), so an entry never outranks the page.
- Search and snippets use the plain text.
- **Tests:** script, `javascript:` and data links, raw HTML, `<img onerror>`, a heading shift, and a Turkish text round-trip.

## Step 5: pages

**New entry (`/log/new/`), the quick flow (DESIGN §7.1: under 30 s on a phone, one screen).** The page has one `.lf` form, top to bottom.
1. **Type:** a row of five radio chips, pre-selected from the context (see the links below).
2. **Title** (the only required field). It has `autofocus` on desktop only. On a phone, the keyboard would otherwise cover the type chips.
3. **What happened:** a textarea with a "Markdown" hint.
4. **Date:** today.
5. **Test results** (shown when Test is chosen; a `<details>` that is open for tests):
   - one select per capability (— / Success / Partial / Failed);
   - the Flight checkbox;
   - **Measurements:** 3 empty rows of type and value, with the unit shown from the type;
   - **Other values:** 2 empty rows of key, value and unit;
   - "Add a row" (JS clones an empty row of the Django formset). Without JS, the 3 and 2 rows are enough.
6. **More details** (a closed `<details>`): configuration (pre-filled), model element (grouped by layer), subteam, and language (Detect / English / Turkish).
7. **Save entry** (primary). It redirects to the entry in the log, `/log/#entry-<pk>`, with the entry open.

Without JS, the Test section is always shown, with a hint that it applies to test entries. The server ignores results on other types and says so next to the field. Errors re-render the page (status 400) under the field, and focus moves to the first invalid field (step 1).

**Taps on a phone:** New entry (1), the title typed, then Save (2). The commit message counts them.

**Where "type from context" comes from:**
- the analysis page's **Log a test** links: `/log/new/?type=test&capability=fs`;
- the Architecture details card's **New entry about this element**: `/log/new/?node=F10`;
- the log list filtered to a type: `?type=<that type>`.

**Edit (`/log/<pk>/edit/`):**
- It uses the same form.
- When the actor is not the author, a **Reason** field appears and is required, with the hint "You are editing Deniz Koç's entry; say why."
- A member opening someone else's entry gets 403, and a viewer gets 403.

**Delete:** a **Delete entry** disclosure on the open entry, with a reason, using the step 1 pattern for its error.

**Project log (`/log/`):**
- **Title block:** entries, Needs translation, and tests this week.
- **"This week" cards** (`.week`): tests, passed, partial, failed and **Q4**. A card lights only when its number needs attention: failed > 0 (red), and the fifth card (**Q4**).
- **Capability status panel:** for each capability, its status (Not tried / Success / Partial / Failed), the date and the entry title linked. It uses `.st` (icon plus word).
- **Filters** (`form.filters[data-auto]`, the Activity pattern):
  - Type, Author (people with entries, plus "Imported"), Language (All / English / **Needs translation**), Capability, From–To, and search;
  - it swaps `#results`, `.tblock` and `#clear-slot`.
  - On a phone, a "Filters" button shows the count of active filters.
- **The list.** It is the timeline component (`nested` off), grouped by the **entry date**, with "4 entries" on the dimension line, and 50 per page with the existing pager.
  - The component is refactored so that the day frame (`audit/_timeline.html`) includes an **item template**:
    - `audit/_event.html` for Activity and the person page, unchanged in output, checked by their snapshots;
    - `logbook/_entry.html` for the log.
  - **Summary line:** the author's subteam dot and name ("Imported · Claude (from chat)" for the seed), the title in semibold, the result marks (✓ / ◐ / ✕ with the capability's short name), a type tag, and a **TR** tag when Turkish. The time column shows the type tag instead of a time, because entries carry a date, not a time.
  - **Open:** the rendered text, configuration, the model element chip, results, measurements (label, value and unit), other values, the author, created and edited times, and links: Edit (when allowed), Delete, **This entry**, and the entry's history.
  - An empty state for no entries at all, and another for no matches.
- **Entry address (`/log/<pk>/`):** it redirects to the list page that holds the entry, opened and focused (the `/activity/<id>/` pattern). Its audit history is shown under it, nested (SPEC §3 S).

**Test analysis (`/analysis/`):**
- **Title block:** test entries, the success rate, and "verified n / 10".
- **Headline:** test entries; capability attempts; the overall success rate; "n of 10 capabilities whose last attempt succeeded"; verified count.
- **The table, one row per capability:**
  - the name, linked to the log filtered to it;
  - attempts, and a S/P/F stacked bar scaled to the most-attempted capability (status colours with icons, plus the counts as text);
  - the rate, the streak, first success and last attempt;
  - a **Verified** badge when the streak reaches N;
  - **Log a test.**
  - On a phone the table becomes labelled blocks.
- **The rule:** "Verified: 3 successes in a row." Admins get a **Change** disclosure, which changes it with an audited reason.
- **Measurement types panel:** code, label and unit. Admins can add, edit and retire.
- **Not in this milestone:** the S items (time chart, CSV export) move to the Milestone 6 exports.

**Architecture:**
- The element progress now includes capability results (no template change).
- The details card gains **New entry about this element** (for members) and a "Log entries" count linked to the log filtered by element (`?node=`, an extra filter).

**Permissions.** Every write view uses `role_required(Role.MEMBER)` outermost and `require_POST`. The service rechecks author or admin. The forms are plain `Form`s or formsets, never `ModelForm`, with explicit fields. `author`, `seed_key`, `search_text` and `lang` (when detected) are set by the server.

## Step 6: `import_seed` gains the log

- `progress/seed.py` now delegates `log` to `logbook/seed.py`.
- **Validation first:** types, dates, title length, a known `ref` (unknown → abort with nothing written), `res` keys being live capabilities, and result codes 1–3 mapped to failed, partial and success.
- **Creating entries:**
  - Upsert by `seed_key` = the seed `id`, **creating only**: an existing entry is never overwritten, because the team may have edited it.
  - `author` is null, and `author_label` = `by`.
  - `lang` comes from the file and is marked manual.
  - `created_at` is the date at 12:00 local (D53).
  - Each new entry writes `log.create` with actor system and `after.source = "seed"`.
- **Rerun:** "No changes." `result.later` is now `["inv"]` only.

## Order of work (one commit each; ruff, pytest, the affected snapshots and the guidelines check green before each)

1. **Form errors where the form is** (step 1), with its tests and DESIGN.md. Snapshots: team, calendar, architecture.
2. **Dependencies** (after **Q1**): `markdown-it-py`, `mdurl`, `nh3` pinned in `requirements.txt`. The `logbook` models, migrations (including the six types), read-only admin, services, the audit codes and describers, the Markdown filter, and `detect_language`. Tests.
3. **The seed log** (step 6). Tests.
4. **Log pages:** new, edit, delete, entry address, the list with filters, the cards and the panel, the search group, and the timeline item refactor. Tests, plus `arch.js`/`site.js` row cloning within the budget test.
5. **Test analysis:** stats, the verified rule, measurement types, `latest_capability_results` live, and the node progress check. Tests.
6. **Visual scene and design QA.**
   - The scene: seed entries, plus 4 test entries through the services (results, measurements, one Turkish, one edited by an admin with a reason, one deleted).
   - New pages: `log`, `log-filtered` (Needs translation), `log-new`, `log-new-test`, `log-entry` (open), `log-edit-other`, `analysis`. The phone rules and fill checks pick them up.
   - The full design QA loop (new pages, end of milestone): report in `docs/design/qa/`, and fixes.
   - DESIGN.md components: entry item, result mark, measurement rows, the analysis table and bar, Verified badge, the "This week" cards (updated), and the measurement types panel.
   - README (import commands); DECISIONS D55–D60; SPEC §12 M4 marked done.

## Tests (pytest; `new_events` for every audited action, D38)

- **Model:** every check constraint (a blank title, a deleted entry without a reason, no author and no label, a flight on a non-test entry, an unknown result code, streak 0).
- **Services:**
  - create, edit (own; another member → PermissionDenied; admin without a reason → error; admin with a reason → one `log.edit`);
  - delete (a reason is needed);
  - results and measurements refused on non-test entries;
  - a retired type refused;
  - language detection and the manual override kept across edits;
  - `search_text` is updated on edit;
  - `latest_capability_results` (by date, then pk; deleted entries skipped);
  - `capability_stats` for every column, partials included;
  - the streak and verified at N = 1, 3 and 5;
  - `this_week` at the week's edges (Sunday 23:30 and Monday 00:30 local);
  - `node_progress` reaches "done".
- **Views:** every write URL: anonymous → sign-in, viewer → 403, member → OK with the event, another member's entry → 403, GET → 405. Also: CSRF enforced; forged `author`, `seed_key` and `lang` values ignored; the filters (each one, and combined); a Turkish-folded search ("ucus" finds "uçuş"); pagination; the entry address redirect; a deleted entry → 404 for its address.
- **Markdown:** the XSS cases in step 4.
- **Seed:** 7 entries, authors as labels, links resolved, an exact rerun with no changes, an entry edited in the app not overwritten, an unknown `ref` aborting.
- **Budget:** `core/tests/test_budget.py` still passes.

## Verification

- `ruff check`, `ruff format --check`, `pytest`, `pytest visual`, `python manage.py check` and `makemigrations --check`.
- **Fresh DB:** `migrate` → `import_model` → `import_seed` ×2 (the second reports no changes) → `runserver`.
- **In the browser:**
  - on a 390 px phone, New entry → title → Save in under 30 s;
  - log a failsafe test with results and a measurement;
  - watch `fs`, `F10` and `rc` on Architecture gain progress;
  - filter Needs translation;
  - search "ucus";
  - edit another member's entry as an admin (a reason is asked for);
  - delete an entry;
  - change N, and watch Verified update;
  - check Activity.
- **The design QA loop** (CLAUDE.md, new pages): screenshots, critique, Impeccable audit and polish, Lighthouse mobile, a trace with CLS 0, the transfer budget, guidelines and the accessibility review, then the baselines.

## Review findings (schema-reviewer, security-reviewer) and how the plan changes

These override the sections above where they differ. The full reviewer reports go in `docs/plans/milestone-4-review.md`.

**Schema: accepted**
1. **Child rows are updated in place, not replaced.**
   - `CapabilityResult` is upserted by `(entry, capability)`.
   - `Measurement` and `InfoRow` gain unique `(entry, order)` and are updated by position. Only the surplus rows are removed.
   - Child rows are owned parts of an entry. The service may hard-delete them, and only it can (D58). Their history is the `log.edit` event, which carries the before and after lists.
   - A re-save of identical rows records nothing.
2. **Latest result.**
   - An index on `CapabilityResult(capability, entry)`.
   - The tie order `(entry.date, entry.pk)` is written down in D59.
   - A test: changing an older entry's date moves its result.
3. **A type that leaves Test** removes the results and measurements (Flight is cleared), and the `log.edit` diff lists them. Tested.
4. **Migrations.**
   - The `Action` `AlterField` lives in `audit`'s own migration, and `logbook` depends on it. A choices-only change emits no SQL (as in `audit` 0002–0004).
   - The six types are created in a **separate** `RunPython` migration that uses the historical model, with a reverse.
   - That migration writes one `measurement_type.create` event with actor "system" (D7), so the registry's history starts complete.
5. **`Measurement.value`.**
   - A check `value >= 0`: all six types are non-negative.
   - The form accepts "1,5" as 1.5.
   - Precision is validated in the form, never surfaced as a database error.
6. **`MeasurementType`.**
   - `code` is not a parameter of `edit_measurement_type`, and `save()` refuses a changed code.
   - Not-blank checks on `code`, `label` and `unit`. The slug format is checked in the service, and `label` is unique, case-insensitive (`Lower`).
   - It is its own model, not `Imported`.
   - Retired types can't be chosen for new rows, but an edit keeps the ones an entry already has. Admins can **Restore** a retired type (`measurement_type.restore`).
7. **`TestRules`** is a singleton by a check `pk = 1`, with the row created by the migration. It gains `updated_at` and `updated_by`.
8. **Seed and author checks on `LogEntry`.**
   - `seed_key` is set only when there is no `author`.
   - `author` set ⇔ `author_label` empty, and `author` null ⇔ the trimmed label is not blank, so there is one source of truth.
   - `updated_by` is added.
   - The soft-delete check is the strict one, without Item's `origin` clause, so seeded entries can be deleted too.
9. **Smaller points.**
   - `lang` has choices with the default `en`.
   - `subteam` has a choice check.
   - `import_seed` runs in one `atomic()`.
   - The week uses `timezone.localdate()`.
   - A test checks that every write path recomputes `search_text`.

**Security: accepted**
1. **Form errors.**
   - `flash_form_error` accepts only anchors built by the server, matching `^[a-z0-9-]{1,40}$`, and raises otherwise. Anchors are never taken from the request.
   - The redirect is `reverse()` plus that fragment.
   - The error text comes only from `form.errors` or our own `ValidationError`s, and is rendered with autoescape.
   - `MESSAGE_STORAGE` becomes `SessionStorage`, so error text never sits in a cookie.
   - A forged-anchor test.
2. **Markdown.**
   - markdown-it-py with `html_block`, `html_inline` and `image` **disabled**, linkify off, and `validateLink` kept.
   - The heading shift is done on the token stream (`heading_open.tag`), clamped at h6.
   - nh3 settings:
     - `attributes={"a": {"href"}}` only;
     - `url_schemes={"http","https","mailto"}` and `url_relative="deny"`;
     - `link_rel="noopener noreferrer nofollow"`;
     - `strip_comments=True`;
     - no generic attribute prefixes.
   - The filter returns `mark_safe` only on nh3's output, and an empty string for None.
   - The 20 000-character cap is enforced in the service too, because the seed bypasses the form.
   - Tests:
     - `JaVaScRiPt:`, an entity-encoded `javascript:`, `data:`, `//evil`, and an autolinked `<javascript:…>`;
     - `![x](…)` gives no `<img>`;
     - raw HTML is escaped;
     - a 5 000-deep `>`/`[` nesting renders in under 1 s.
3. **Authorization.**
   - The author or admin check runs **after** `select_for_update` inside the transaction.
   - "The author" means `author_id == actor.id`; a null author is never the actor.
   - A demoted or deactivated author loses edit and delete (`has_role` is checked in the service).
   - A deleted or unknown pk returns 404 after the role check.
4. **Formsets.**
   - `formset_factory` only: no `id`, `entry` or `DELETE` fields.
   - `max_num=20`, `absolute_max=20`, `validate_max`.
   - `ModelChoiceField`s over live capabilities, and over live types plus the ones already on the entry.
   - Duplicate capabilities are rejected in the formset's `clean`. Decimals refuse NaN and Infinity.
   - A test: `TOTAL_FORMS=100000` gives a form error, not a 500.
5. **Filters and search.**
   - `q` is capped at 100 characters and 8 words, here and in `core/search.py`.
   - A GET filter form validates type, language, capability, author (int) and the dates. A `from` after `to` is a form error, as on Activity. Invalid values never cause a 500.
   - `node` is matched by key against live nodes only.
6. **`/log/new/` context parameters** are validated against the choice sets and used only as initial values. Invalid ones are ignored and never echoed.
7. **Audit snapshots** list explicit fields only, never `search_text`. Describers and search use the person's name, never an email.
8. **Seed validation:**
   - `id` matches `^l\d+$`;
   - the title and text within the form limits, and `by` ≤ 200;
   - the date parses;
   - result codes come from the whitelist 1–3;
   - the path is given only by the command.
9. **Row cloning** copies only the row's inputs, renumbers the `-<n>-` names and ids and `TOTAL_FORMS`, and stops at 20. The server limit is the control. The log form posts normally (no fetch); the existing fetch forms keep `X-CSRFToken`.
10. **Admin panels** (measurement types, the verified N) use `role_required(Role.ADMIN)` outermost. N is limited to 1–20 in the form and by the check.
11. **Tests:**
    - an XSS title and configuration in the list, the search results and an Activity sentence;
    - `?q=` of 10 000 characters;
    - a language filter value of `<script>`;
    - a demoted author editing their old entry.

**Not taken**
- **Storing only an excerpt or hash of `text` in the audit snapshot (security 7).** The audit is the record of who changed what (SPEC §3), and the paper may need the old wording. The full text is kept when it changed; it is capped at 20 000 characters, and Activity shows the first 300 characters with a link to the entry. With 8 users the table stays small.
- **A per-user write rate limit now (security 13).** It stays in Milestone 7 (SPEC §12). Until then the caps above (q, formset rows, text length) bound the cost of one request.
- **Hiding a deleted entry's title from Activity (security 8).** Activity is the team's record and shows what was deleted and why. Deleted entries leave the log list, the filters, search and the analysis.

## Decisions (Tunay, 2026-12-07)

The plan and the review changes are approved. The answers:

- **Q1 Markdown:** markdown-it-py (with mdurl) and nh3, pinned in `requirements.txt`.
- **Q2 Entry subteam:** yes, a `subteam` field on the entry, pre-filled from the author.
- **Q3 Flights:** a flight is a test entry with a Flight checkbox; results and measurements only on test entries.
- **Q4 Fifth card:** "Issues this week", lit when more than 0; DESIGN.md is updated.
- **Q5 Verified N:** admins set it, audited, with a reason.

Each answer gets a DECISIONS entry in the commit that builds it.

## Next

Implementation starts at step 1 of "Order of work" when Tunay says "go". The reviewers' reports and the outcome of each finding are in `milestone-4-review.md`.
