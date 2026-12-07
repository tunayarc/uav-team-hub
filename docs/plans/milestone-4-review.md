# Milestone 4 plan: review findings

The plan is `milestone-4.md`. Two agents reviewed its draft on 2026-12-07, before any code: `backend-design:schema-reviewer` and `backend-design:security-reviewer`. This file keeps each finding in short form with its severity and its **outcome**. The outcomes are folded into the plan's section "Review findings and how the plan changes", which Tunay approved on 2026-12-07.

Outcomes:
- **Accepted:** the plan changed as the reviewer asked.
- **Changed:** accepted in a different form, with the reason.
- **Not taken:** the reason is given.
- **Already so:** the plan or the code already does it.

## Schema review

The reviewer read the plan, `deadlines/models.py` and `progress/models.py`, and grepped `arch/models.py`, `audit/actions.py` and `progress/seed.py`.

### Blockers

| # | Finding | Outcome |
|---|---|---|
| S1 | Replacing the child rows (results, measurements, other values) "as a whole" on every save churns their primary keys. That breaks future links to them, such as the Milestone 5 gallery or the Milestone 6 export. It also conflicts with the no-hard-delete and PROTECT rules. | **Accepted.** `CapabilityResult` is upserted by `(entry, capability)`. `Measurement` and `InfoRow` gain unique `(entry, order)` and are updated by position; only the surplus rows are removed. D58 records that child rows are owned parts of an entry: only the service may hard-delete them, and their history is the `log.edit` before/after lists. Saving identical rows again records nothing. |
| S2 | The latest-result query looks results up by capability, but the planned index helps only the list. The tie order on a DateField also needs writing down. | **Accepted.** An index on `CapabilityResult(capability, entry)`. D59 fixes the tie order `(entry.date, entry.pk)`. A test checks that changing an older entry's date moves its result. |
| S3 | "Results only on test entries" spans two tables, so no database check can enforce it. An edit from Test to another type would leave results behind. | **Accepted.** When an entry stops being a test, the service removes its results and measurements and clears Flight. The `log.edit` diff lists what was removed. Tested. |
| S4 | Migration order and safety. The `AlterField` on `auditevent.action` belongs in `audit`'s own migration, and the six types need a separate `RunPython` migration on the historical model, with a reverse. The six types would also be created with no audit event. | **Accepted.** On "no SQL": Django treats `choices` as a non-database attribute, so the `AlterField` is a no-op even on SQLite, as `audit` 0002–0004 already show. The types' migration writes one `measurement_type.create` event with actor "system" (D7). |

### Should fix

| # | Finding | Outcome |
|---|---|---|
| S5 | `Measurement.value`: state the sign and range; accept the Turkish decimal comma; catch precision errors in the form. | **Accepted.** Check `value >= 0` (all six types are non-negative). The form reads "1,5" as 1.5 and validates the digits. |
| S6 | `MeasurementType.code` is immutable only by convention. Unit and label need checks, and the reviewer asked about un-retire and about editing an entry that uses a retired type. | **Accepted.** `code` is not a parameter of the edit service, and `save()` refuses a changed code. Not-blank checks on code, label and unit. The slug format is checked in the service, and the label is unique (case-insensitive). The model does not subclass `Imported`. An edit keeps a retired type the entry already uses. Admins can **Restore** a retired type. |
| S7 | A single-row `TestRules` table is held only by an application rule. | **Accepted.** A check `pk = 1`, the row created by the migration, plus `updated_at` and `updated_by`. |
| S8 | `seed_key` needs checks that tie it to seeded entries. The reviewer also asked to rename it `key`, and to note that a seed fix never reaches existing rows. | **Accepted** the check: `seed_key` only when there is no author. **Not taken:** the rename (`seed_key` says where it comes from; `key` on Item means a model key). Create-only is intended and documented in the plan (step 6). |
| S9 | `lang` should have choices and a default; detection must not overwrite a manual choice. | **Accepted.** Choices with default `en`. Detection runs only while `lang_manual` is false (this was already in the plan, and is tested). |
| S10 | The author check should use Trim/Length. The reverse should hold too (an author means no label). `updated_by` is missing. | **Accepted.** Author set ⇔ label empty; author null ⇔ trimmed label not blank. `updated_by` added. |
| S11 | The soft-delete check: use the strict variant, but do not copy Item's `origin` clause. | **Accepted.** Seeded entries can be deleted too. |
| S12 | Store results as codes, not 1–3. | **Already so.** |
| S13 | No database length check on the title is needed while the form is the only way in. | **Already so.** The seed also goes through the service, which caps lengths (security finding 2). |
| S14 | Indexes for the filters; unique `(entry, order)` on the child rows. | **Accepted.** Django already indexes every ForeignKey (`node`, `author`); this will be checked with `sqlmigrate`. |

### Nits

| # | Finding | Outcome |
|---|---|---|
| S15 | Use `created_at` as a second tie-breaker within a day? | **Not taken.** The primary key gives the same creation order. |
| S16 | Add a choice check on `subteam`. | **Accepted.** |
| S17 | Test that every write path recomputes `search_text`. | **Accepted.** |
| S18 | Seeded rows created at 12:00 local, consistent with D53. | **Already so.** |
| S19 | `result.later` becomes `["inv"]`; update the places that hard-code it. | **Accepted.** |
| S20 | Run `import_seed` in one `atomic()`. | **Already so** (`progress/seed.py`). The log part runs in the same transaction. |
| S21 | The week uses `timezone.localdate()`, never the UTC date. | **Accepted.** Tested at the week's edges. |
| S22 | A seeded entry has no author, so every editor is "not the author". | **Already so** (intended: admins only, with a reason). |

## Security review

The reviewer read the plan, `arch/views.py` and `accounts/permissions.py`.

### Blockers

| # | Finding | Outcome |
|---|---|---|
| X1 | The form-error flash takes an anchor that ends up in a redirect and in an `id`, and form errors can echo user input. | **Accepted.** Only anchors the server builds are accepted, matched against `^[a-z0-9-]{1,40}$`; anything else raises. The redirect is `reverse()` plus that fragment, and never a `next` URL. The text comes only from `form.errors` or our own `ValidationError`s and is autoescaped. A forged-anchor test. |
| X2 | The Markdown pipeline (stored XSS) needed its details fixed: link attributes, relative and protocol-relative links, the image syntax, raw HTML and linkify, how headings shift, the filter's return value, and length and nesting limits. | **Accepted.** markdown-it-py with `html_block`, `html_inline` and `image` disabled, linkify off and `validateLink` kept. Headings shift on the token stream, clamped at h6. nh3: `attributes={"a": {"href"}}`, `url_schemes={"http","https","mailto"}`, `url_relative="deny"`, `link_rel="noopener noreferrer nofollow"`, `strip_comments=True`. `mark_safe` only on nh3's output. The 20 000-character cap is also enforced in the service. Tests for the attack strings and for deep nesting. |
| X3 | Edit and delete authorization had gaps: the author's role at edit time, the author compared by id, the check inside the lock, and deleted entries. | **Accepted.** The check runs after `select_for_update`. "Author" means `author_id == actor.id`. A demoted or deactivated author loses edit and delete. A deleted or unknown entry is 404 after the role check. |

### Should fix

| # | Finding | Outcome |
|---|---|---|
| X4 | Mass assignment through formsets: forged ids, retired types, duplicate capabilities, huge row counts, NaN. | **Accepted.** `formset_factory` (no `id`, `entry` or `DELETE` fields). `max_num` and `absolute_max` 20 with `validate_max`. Choices over live capabilities, and over live types plus the ones already on the entry. Duplicates are rejected in `clean`; NaN and Infinity are refused. Tested with `TOTAL_FORMS=100000`. |
| X5 | Search and filter cost: `q` length and word count, invalid GET values, date ranges. | **Accepted.** `q` ≤ 100 characters and ≤ 8 words, also in `core/search.py`. A validated GET form; `from` after `to` is a form error; nothing returns a 500. |
| X6 | `/log/new/` context parameters are untrusted. | **Accepted.** They are validated against the choices, used only as initial values, and never echoed. |
| X7 | Audit snapshots: no `search_text`; store only an excerpt or a hash of `text`; no request data. | **Accepted** for explicit fields with no `search_text`. **Not taken** for the excerpt or hash: the audit is the record of who changed what (SPEC §3), and the paper may need the old wording. The full text is kept when it changed (capped at 20 000), and Activity shows the first 300 characters. The IP stays as decided in D9, visible to admins only. |
| X8 | Leaks in describers and search; a deleted title staying visible. | **Accepted** for names only, never an email. **Not taken** for hiding a deleted title from Activity: Activity is the team's record of what was deleted and why. Deleted entries leave the log, search and the analysis. |
| X9 | Seed validation (untrusted JSON). | **Accepted.** `id` matches `^l\d+$`; lengths match the form limits; `by` ≤ 200; the date parses; result codes come from the whitelist 1–3; the path comes from the command only. |
| X10 | CSRF on fetch, and row cloning. | **Accepted.** Cloning copies only the row's inputs, renumbers the names, ids and `TOTAL_FORMS`, and stops at 20. The log form posts normally. Existing fetch forms keep `X-CSRFToken`. `X-Requested-With` never decides access. |
| X11 | Messages in the cookie storage expose error text. | **Accepted.** `MESSAGE_STORAGE = SessionStorage`. |

### Nits

| # | Finding | Outcome |
|---|---|---|
| X12 | The entry address redirect is built with `reverse()` and `<int:pk>`. | **Already so** in the plan. |
| X13 | A rate limit on POSTs now. | **Not taken.** It stays in Milestone 7 (SPEC §12). Until then the caps on `q`, rows and text length bound the cost of one request. |
| X14 | Enforce the immutable `code` in the service and the form, not by convention. | **Accepted** (same as S6). |
| X15 | Admin panels use `role_required(Role.ADMIN)` outermost; N clamped to 1–20. | **Accepted.** |
| X16 | `select_for_update` is a no-op on SQLite. | **Noted.** The check constraints and service checks hold locally; it takes effect on PostgreSQL. |
| X17 | Extra tests: a forged anchor, XSS in a title and a configuration (list, search, Activity), a 10 000-character `q`, a 100 000-row formset, a demoted author, a `<script>` language value. | **Accepted.** |

## Outcomes that changed while building (2026-12-08)

- **No database-level subteam check** on `LogEntry` (schema S9): `arch` uses `choices` only, and the service runs `full_clean`. Same level as the rest of the app.
- **`author_label` is a constraint**: the author is set exactly when the label is empty (S8), so the seed's label cannot sit next to a real author.
- **Fifth "This week" card** is "Issues this week" (Q4), as planned.
- **Entries carry a date, not a time**, so the timeline's time column shows the type tag.
