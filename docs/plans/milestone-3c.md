# Milestone 3c: score (SPEC §10c, §10e)

Status: **done 2026-12-30** (QA: `docs/design/qa/2026-12-30-milestone-3c.md`). Approved by Tunay, 2026-12-29, with three changes (see "Decisions" at the end).

## Context

The page answers two questions: how many of the 110 points would we get, and what should we work on next? The formulas compare us with the best team in each item, so the answer depends on a field we do not know. The plan keeps three kinds of numbers apart: **data** (from our log and inventory), **estimate** (typed in by a member) and **assumption** (about the other teams).

Today the database has no flight, no weighed part and no box size. On the first day almost every value of ours is an estimate, and the page must say so.

## Scope

- **In:** V7's formula with its coefficients as data, our values, three preset fields, manual entry, flight simulation, saved scenarios, a comparison and improvement advice.
- **Out:** the generator of random fields (now a Should in SPEC §10c, for later), rotary wing, the report score (it is not part of the 110), prize money, any new dependency. **None is needed.**

## The formulas (fixed wing)

Read from an image of p. 62 and compared with the extracted text. Our PDF is byte for byte the file TEKNOFEST publishes today (same SHA-256). Page numbers are the printed ones.

**Task 1** (p. 62)

P1 = c · [ 6 · Vmin/V + 6 · Smin/S + 6 · Wmin/W + 12 · Tmin/T ] − penalty

**Task 2** (p. 62)

P2 = c · [ 4 · Vmin/V + 4 · Smin/S + 4 · Wmin/W + 20 · L/Lmax + 10 · A4min/A4 + 20 · A2min/A2 + 8 · Tmin/T ] − penalty

**Total** = video + P1 + P2 (p. 61)

| Term | Turkish name in V7 | Meaning | Best of the field | Pages |
|---|---|---|---|---|
| V | Vol | Volume of the storage box: outermost measures, handles not counted | Lowest | 62; 29 |
| S | t,haz | **Setup** time, with the added touches | Lowest | 62; 29, 30 |
| W | W0 | Mass without payloads | Lowest | 62; 27, 36, 41 |
| T | t,uçuş | Flight time of that task, from line to line | Lowest among teams that **succeeded** in that task | 62; 30, 37, 40 |
| L | Wyük | Payload carried | Highest **total** payload | 62 |
| A4, A2 | d4x4, d2x2 | Distance from the target's centre to where the payload comes to rest | Lowest | 63; 28, 39 |
| c | c | 1 with autonomous take-off, flight and landing; 0.7 with a manual take-off and/or landing | – | 62; 30 |
| Penalty 1 | Ceza Puanı 1 | Conduct, or a part that was not in the box: 0 to 5 | – | 61, 63; 29 |
| Penalty 2 | Ceza Puanı 2 | A pole passed on the inside once: 10 (the table says 0 to 10) | – | 61, 63; 30 |

**The maximums are right.** Task 1: 6 + 6 + 6 + 12 = 30. Task 2: 4 + 4 + 4 + 20 + 10 + 20 + 8 = 70. Video 10. Total **110**, as in Table 2 on p. 61.

### Worked example (becomes a test)

All numbers are invented for the arithmetic.

| | Box | Setup, Task 1 / 2 | Empty mass | Payload | Time, Task 1 / 2 | 4×4 | 2×2 | Video |
|---|---|---|---|---|---|---|---|---|
| Best of the others | 40 L | 120 s | 1500 g | 2000 g | 60 / 150 s | 0.5 m | 0.5 m | – |
| Ours | 50 L | 160 / 200 s | 2000 g | 1600 g | 80 / 200 s | 1.0 m | 2.0 m | 8 |

- **Task 1** = 6 · 0.8 + 6 · 0.75 + 6 · 0.75 + 12 · 0.75 = 4.8 + 4.5 + 4.5 + 9.0 = **22.8**
- **Task 2** = 4 · 0.8 + 4 · 0.6 + 4 · 0.75 + 20 · 0.8 + 10 · 0.5 + 20 · 0.25 + 8 · 0.75 = 3.2 + 2.4 + 3.0 + 16 + 5 + 5 + 6 = **40.6**
- **Total** = 8 + 22.8 + 40.6 = **71.4**. Take-off mass 3600 g, allowed.

More cases for the same test:
- **Manual landing and one inside pole in Task 2:** 0.7 · 40.6 − 10 = 18.42, total 49.22. With the penalty inside the bracket it would be 21.42.
- **We are the best:** our 2×2 drop is 0.25 m, so that term is 20 and not 40. Task 2 = 55.6.
- **The limit of 20 m:** a 4×4 drop at 20.00 m gives 10 · 0.5/20 = 0.25; at 20.01 m it gives 0.
- **Best in everything, video 10:** 10 + 30 + 70 = 110.

## The traps, checked against V7

Your list first. "Holds" means V7 says it.

| Trap | V7 | What we do |
|---|---|---|
| The best value includes our own | **Holds.** Every minimum and maximum is "tüm takımlar arasındaki" (pp. 62–63) | Compare with the better of the field's best and ours. No ratio exceeds 1 |
| Drop distance of 0 | **V7 says nothing**, and the formula divides by it | See **S3** below |
| Drop over 20 m | **Holds** (pp. 28, 39). Only that target's points are lost, not the task. Exactly 20 m still counts | 0 for that term; such a drop never sets the field's best |
| Highest mass reached | **Only partly.** p. 41 says "the highest mass the aircraft reached during the competition is included in the calculation". It does not say *unloaded*, and it names no term | See **S2** below |
| Task 1 before Task 2 | **Holds, and is stricter:** without a successful Task 1, Task 2 may not even be tried (pp. 30, 36) | Task 2 gives 0 without Task 1 |
| Best flight of each task | **Holds**, on p. 26, outside your page list. At most 4 flights for both tasks | See the first row of the next table |
| The 0.7 factor, penalties outside the bracket | **Holds** (p. 62): the factor does not shrink a penalty. The 2025 rulebook (V4, p. 45) had the penalty **inside**, so older spreadsheets are wrong for 2026 | As printed |
| Payload against empty mass | **Holds** (pp. 26, 34): 4 kg with payloads, and exactly 4000 g is allowed | Advice and scenarios never go over the limit of the active rulebook |

More that I found:

| Trap | V7 | What we do |
|---|---|---|
| One flight counts as a whole | The highest-scoring **flight** counts (p. 26), not the best value of each term | A flight is scored with its own values only |
| "t,haz" looks like preparation time | Its definition is setup time, "İHA kurulum süresi" (p. 62). Preparation has its own 8 minutes and gives no points (p. 29) | Reads `setup_time`, never `prep_time` |
| Added touches | Each adds its own time + 10 s to the setup time (p. 30) | The setup time for the score includes them. The rule check keeps the plain time (R13) |
| Setup differs between the tasks | It includes loading the payloads (p. 29) | Two values, one per task |
| Lap time | The formula uses the time of the whole task, line to line (pp. 30, 62) | Reads `task1_time` and `task2_time`; `lap_time` is not used |
| Payload: one or both | The team's term says "payload", the maximum says "**total** payload" (p. 62) | See **S1** below |
| Detection not shown, or a broken payload | No accuracy points, even on target (pp. 27, 39) | 0 for that term |
| Over 8 min setup, 5 min in Task 1, 10 min in Task 2 | The attempt is lost, or the flight fails (p. 29) | That task gives 0 |

### What V7 leaves open

Until the organisers answer, the page does what the last column says and marks the figure "V7 leaves this open".

| # | Question | Until answered |
|---|---|---|
| S1 | Is the team's payload one payload or both (p. 62)? | Both together. Otherwise nobody could reach more than half of the 20 points, and the maximum would not be 70 |
| S2 | p. 41, highest mass reached: is it the empty mass W0? For both tasks? | Yes to both: the highest unloaded mass. It is the stricter reading |
| S3 | A payload resting exactly on the centre: distance 0 | Ours is 0: full points, because nothing is closer. A rival's is 0: the formula gives everybody else 0, and the page says so |
| S4 | "All teams": only fixed wing? Also teams that never flew? | Fixed wing only. Box, setup and empty mass: every team. Payload and drops: teams that flew Task 2. Times: successful teams, as V7 says |
| S5 | Is penalty 1 taken once from the total (pp. 29, 61) or in each task (p. 62)? | Once, from the total |
| S6 | Pole passed inside: −10 (p. 30) or 0 to −10 (p. 61)? Also R16 | −10 in the task where it happened |
| S7 | Can a task's score be negative? | We show what the formula gives |
| S8 | Factor for a fully manual flight? V7 has none; the 2025 rulebook had 0.5. Also R18 | "Not stated in V7", no score for that flight |
| S9 | How do the 100 marks of the video guide become 10 points? | Divided by 10. The 2022 rulebook did exactly that |
| S10 | Is the field's best setup time taken per task? | One value for both |
| S11 | Is Task 2 still "successful" when a drop scores 0? | Yes, only that term is lost |

## Our values

| Term | Read from | Today |
|---|---|---|
| Empty mass | Latest `takeoff_mass_unloaded`. Without one, the estimate, or the weighed parts without the payloads if heavier; parts alone are a note, not a value (D85) | Nothing weighed |
| Payload | Two weighed units on the aircraft in category Payload, together; a difference between them is a note (p. 27); any other number of them is missing (D87) | No payload part |
| Setup time, per task | Latest `setup_time`; for Task 2 the latest from an entry that also has `task2_time`, else Task 1's value with a note | None logged |
| Flight times | Latest `task1_time`, `task2_time` | None logged |
| Drops | Latest `drop_error_4x4`, `drop_error_2x2` | None logged |
| Autonomous take-off and landing | Latest results of `to` and `land`: both Success gives 1, a logged Partial or Failed 0.7. Not logged is a missing value, not a manual flight | No result |
| Box volume | **Missing.** Two new measurement types, `box_diameter` and `box_length` (mm), logged at a setup test (Q2) | – |
| Video score | **Missing.** Entered by hand, always "estimate", with a note such as "official result, August" | – |
| Penalties, crash on landing, pole passed inside | **Missing.** The total assumes none; a scenario can set them | – |

- "Latest" means the same as in the rule checks (D59). The rule checks' two private look-ups become public functions that both use, so they cannot disagree. If an entry has several values, the worst counts.
- **A missing value** is typed in by a member in one form for all of them. It is labelled "estimate" with name and date. Box, setup, mass and times must be above 0, because the formula divides by them. When data arrives, the data is used and the estimate is shown beside it.
- **While a value is missing** the page never fills it in silently: "At least 31.2 points. 4 values are missing."
- The weighed parts are only a floor for the empty mass, also when some are not weighed (D85).

## Base values: the other teams

### Published results: nothing usable

I searched the TEKNOFEST and TÜBİTAK pages, university and local news, team reports and theses. **I found no published box volume, setup time, mass, payload, flight time, drop distance or task score for this category, in any year.** What exists:

- Rankings with team names only: [TEKNOFEST's competition page, 2018–2026](https://teknofest.org/tr/yarismalar/uluslararasi-insansiz-hava-araci-yarismasi/), [final results 2020](https://teknofest.org/tr/duyurular/teknofest-2020-uluslararasi-iha-yarismasi-final-sonuclari-aciklanmistir/), [TÜBİTAK's list of winners](https://tubitak.gov.tr/sites/default/files/26723/kazananlar_listesi.pdf).
- One mass: a team that took third place for "domesticity" in 2021 names [1.6 kg take-off mass](https://muhendislikdogabilimleri.medeniyet.edu.tr/en/news/our-faculty-team-imu-fw-placed-3rd-in-teknofest-2021-intl-uav-competition). Other rules, and no payload mass given: not usable.
- One score: [83.5 for AeroTED in 2020](https://www.tedu.edu.tr/main/gundem/haberler/aeroted-takimimiz-uluslararasi-iha-yarismasinda-finalde). It was given **before** the flights, so it is not a competition score.
- The formulas of the [2025 rulebook](https://cdn.teknofest.org/media/upload/userFormUpload/Yay%C4%B1mlanan_V4_-_IHA_Yar%C4%B1smalar%C4%B1_Sartnamesi_2025_hJO9s.pdf) (same terms and weights) and the [2022 rulebook](https://cdn.teknofest.org/media/upload/userFormUpload/UAV_2022_RULES_BOOKLET_cOIbV.pdf) (other tasks). So measured values from 2025 or 2026 would fit, if a team shared them.

So **every base value starts as `assumption`** (D49). The best way to real numbers is to ask: finalists of 2026, or the organisers.

### Starting numbers (all are assumptions)

| Item | Weak field | Typical | Strong | Lowest realistic | Step for advice | Where it comes from |
|---|---|---|---|---|---|---|
| Box, L | 60 | 36 | 20 | 20 | −5 | Cylinders of ⌀27 × 105, ⌀22 × 95 and ⌀18 × 80 cm |
| Setup, s | 240 | 120 | 60 | 60 | −30 | Limit 480 s (p. 29); judgement |
| Empty mass, g | 2200 | 1600 | 1200 | 1200 | −100 | Our own design target is 1700 g (R25); judgement |
| Payload, both, g | 1200 | 2000 | 2400 | – | +100 | 4000 g minus the empty mass |
| Task 1 time, s | 110 | 75 | 55 | 50 | −5 | About 1.1 km with poles 150 m apart (p. 26), at 10, 15 and 20 m/s |
| Task 2 time, s | 240 | 160 | 100 | 90 | −10 | Limit 600 s (p. 29); judgement |
| 4×4 drop, m | 3 | 1 | 0.3 | 0.3 | −1 | Over 20 m counts as a miss; judgement |
| 2×2 drop, m | 3 | 1 | 0.3 | 0.3 | −1 | As above |
| Video, points | – | – | – | – | +1 | Not compared with others |

- Every single number has its own status (`assumption` or `calibrated`) and its own source note. Only an admin changes them, and every change is audited.
- `calibrated` is for a published result or our own measurement, and the source must say which.
- A changed value must keep its row in order: weak, typical, strong, and the lowest realistic value not above the strong one.
- **Manual entry:** the scenario form starts from a preset, and any base value can be overwritten there. It is then marked "entered by hand".

## Flights, scenarios, advice

### Flight simulation

- Every live log entry marked Flight gets the score it would have earned. An entry with `task1_time` is a Task 1 flight, one with `task2_time` a Task 2 flight.
- It uses the entry's own measurements and results. 
- **Not logged is not failed.** Without an `f8` result the page says "not logged" and shows what the flight would score if it succeeded, never 0. The same holds for `to`, `land` and `det`: the page names each result that is missing and assumes a success, and a flight without `to` or `land` also shows its score with the factor 0.7.
- Only what was logged as failed counts against the flight: `f8` Failed gives 0, a time over the task's limit gives 0, `to` or `land` Failed or Partial gives the factor 0.7, `det` Failed gives no accuracy points. `f8` Partial reads "partial", with the score if it succeeded.
- Box volume, empty mass and payload come from our values when the entry has none, and say so. What is still missing gives nothing: "at least 14.1 of 30".
- The score is always computed from today's log, so correcting an entry corrects its score. It also moves when our box volume or empty mass changes. **To keep a flight as it was, "Save as scenario"** copies its values.

### Scenarios

- A scenario is a named copy of all values, ours and the field's, each with its origin. Members save them.
- It never changes. To change one, copy it and save again. It also keeps the limits it was judged by (4 kg, times, 20 m), so "Rev B, March" still means the same in September.
- It belongs to an active or archived rulebook version, never to a draft.
- "Try" shows the total without saving. A take-off mass over the limit is refused: "4120 g is over the 4000 g limit: eliminated (pp. 34, 61)."
- **Compare:** up to 4 columns, flights and scenarios mixed, all against **one** field chosen at the top: a preset, or the field saved in one of the scenarios. Otherwise a stronger field would look like a worse aircraft. Each scenario's own total, with its own field, stands on its page.

### Improvement advice

- For each item: the score with one step better, minus the score now, by the same function. Sorted by gain. The larger gains in the worked example:

| Change | Gain | Formula shown |
|---|---|---|
| 2×2 drop −1 m | +5.0 | 20 · 0.5/2.0 = 5.0 → 20 · 0.5/1.0 = 10.0 |
| 4×4 drop −1 m, stopped at 0.3 m | +5.0 | 10 · 0.5/1.0 = 5.0 → 10, the best of the field |
| Setup −30 s | +1.5 | 6 · 120/160 + 4 · 120/200 = 6.9 → 6 · 120/130 + 4 · 120/170 = 8.4 |
| 100 g from the airframe to the payload | +1.4 | 7.5 + 16 = 23.5 → (6 + 4) · 1500/1900 + 20 · 1700/2000 = 24.9 |
| Payload +100 g | +1.0 | 20 · 1600/2000 = 16 → 20 · 1700/2000 = 17 |
| Empty mass −100 g | +0.4 | (6 + 4) · 1500/2000 = 7.5 → (6 + 4) · 1500/1900 = 7.9 |

- **4 kg:** "Payload +100 g" appears only if the result stays within the limit. Otherwise only the exchange is offered: 100 g less airframe, 100 g more payload.
- Autonomy is listed too when it is missing: here a manual landing in both tasks costs 19.0 points, more than any other item.
- If we already have the best value of the field, the item says "Already the best of this field: no more points".
- A step never goes below the "lowest realistic" value, so nobody is told to land a payload at 0 m.
- Each step is tested alone. The page says that a heavier or slower aircraft may change other terms, which the formula does not know.

## The pages

One new section, **Score**, after Rules in the rail; on a phone it is under More.

**`/score/`**, top to bottom:
1. **Total if both tasks succeed**, the one large number: "71.4 of 110". Under it: "Typical field, no penalties. 6 values from data, 4 estimates, 8 assumptions." It is never called "expected". A switch Weak / Typical / Strong beside it.
2. **What gains the most points:** three rows with gain and formula, the rest folded.
3. Folded: **Breakdown** (video, Task 1, Task 2; each term with our value, the best value, the points of the maximum), **Our values** (with the estimate form), **Open questions in V7**.
4. Links to Compare, New scenario and The field.

**`/score/compare/`**: flights and scenarios to choose from, then the columns. **`/score/scenarios/new/`**: the form with Try and Save. **`/score/field/`**: the base values with an Edit per number for admins.

- **Origin of every figure**, always as a word and never by colour alone: "data" (with a link to the entry or part), "estimate" and "assumption" as the dashed `.est` pill, "calibrated" as a plain neutral badge.
- **Desktop:** the total and the advice side by side from 1181 px; the breakdown is a table. **Phone:** one column; tables become labelled blocks; compared columns stand under each other per item. Nothing scrolls sideways at 320 px; targets are 44 px.
- Colours stay neutral. Red only for "over 4 kg" and for a flight with a logged failure. No chart.
- No active rulebook, or one without a formula: "2027 V1 has no score formula yet", no number. The page uses the active version; a choice of version appears once a second one has a formula.
- Works without script: everything is a link, a form or `<details>`. No new JavaScript.

## Data model

One new app, `score`, and one table in `rules`. `rules` never imports `score`. The limits (4000 g, 480 s, 300 s, 600 s, 20 m) are read from the checks of the version in use, found by check type and measurement type.

**`rules.ScoreFormula`**
- `version` (one to one, PROTECT), `structure` (which formula in code: `fixed_wing_2026`), `page`, `video_max`, four Task 1 weights, seven Task 2 weights, `manual_factor`, `pole_penalty`, `conduct_penalty_max`. Typed Decimal columns.
- Constraints: nothing negative; factor over 0 and at most 1; `structure` in the list; and for `fixed_wing_2026` the Task 1 weights add up to 30, the Task 2 weights to 70, the video is 10. So a typing error cannot be stored on any path.
- **Import:** `score` becomes a required part of the rules file, as `rules` is. Writing `null` means "no formula" on purpose.
- **Copy** takes every column, also ones added later.
- **Diff and activation:** a changed formula counts as a change. Losing the formula must be ticked as read before activating. The activation page's fingerprint covers it.
- Read-only in the browser; once its version is active, it cannot change.

**`score.BaseValue`** (40 rows, one per number of the table above)
- `quantity`, `slot` (`weak`, `typical`, `strong`, `low`, `step`), `value` Decimal(12,3), `status` (`assumption`, `calibrated`), `source`, `updated_at`, `updated_by` (empty: set by the system).
- Constraints: unique (`quantity`, `slot`); both in their lists; `value` over 0; `source` not blank; the video has only a `step`, and the payload no `low`; the video step at most 10.
- The order within a quantity spans several rows, so the service locks all rows of that quantity, by id, and checks them together.

**`score.Estimate`** (one row per value of ours that a member typed in)
- `quantity` (unique), `value` (empty means "taken back"), `note`, `updated_at`, `updated_by`.
- Constraints: quantity in the list; box volume, setup times, mass and flight times empty or over 0; payload and drops empty or at least 0; video 0 to 10; autonomy 0 or 1. The box is one volume here.

**`score.Scenario`**: `name` (not blank, unique among live ones without regard to case), `note`, `version` (PROTECT), `created_at`, `created_by` (required), soft delete.

**`score.ScenarioValue`**
- `scenario` (PROTECT), `side` (`ours`, `field`, `limit`), `quantity`, `value`, `origin` (`data`, `estimate`, `assumption`, `calibrated`, `manual`, `rulebook`), `source`.
- `field` holds the best values of the others, as they were when saved. `limit` holds the five limits.
- Constraints: unique (`scenario`, `side`, `quantity`); all three codes in their lists; the same value rules as `Estimate`. Autonomy is stored as yes or no, never as 0.7.
- Written once: no service changes it, and a test checks that.

Totals are computed when shown, from stored values, stored limits and a formula that cannot change.

**Locks:** score services never take the rules guard, so they cannot deadlock with a rule change.

**Roles**

| | Viewer | Member | Admin |
|---|---|---|---|
| Read everything, try values | yes | yes | yes |
| Type in our estimates | no | yes | yes |
| Save a scenario | no | yes | yes |
| Delete a scenario (reason) | no | own | any |
| Change base values | no | no | yes |

Checked in the view and again in the service, which reads the role from the database. Ids are looked up among live rows only.

**Audit events:** `score.estimate`, `score.base_value`, `scenario.create`, `scenario.delete` (joins the list of actions that need a reason). The formula goes into the existing `rulebook.create` and `rulebook.update` events, with a label, so that Activity shows it. Notes stay out of the events. "Try" changes nothing and is not audited.

**Migrations on PostgreSQL**
- New, empty tables and one table that points to `rules_rulebookversion`: locks of milliseconds. The new audit codes emit no SQL.
- Tables and data go into separate migrations; PostgreSQL can refuse both in one.
- `score` adds the starting base values, one audit event per quantity by the system, skipping what exists. Going back does nothing: the table goes with the step before.
- `score` adds the two box measurement types the way `rules/0002` did: it skips an existing code, reports a name that is taken, writes an event, and going back removes only unused types.
- `rules` gives the formula to **every version made from the V7 PDF** (found by the file's hash) that is not deleted and has none, whatever its status, with an event each (Q3). Any other version without a formula, such as a draft with the 2027 PDF, is only named: its formula is not ours to guess. Going back removes only rows with exactly these numbers. A new database gets it from the JSON file.

## Tests

- **Formula:** the worked example and its cases; the maximum of 110; no ratio over 1 for random values; 20.00 and 20.01 m; distance 0 on either side; Task 1 failed; penalties outside the factor.
- **Coefficients:** the migration's numbers equal the JSON's; a copied version scores the same, and the test fails if a new column is not copied; a file without `score` is refused; activating a version without a formula needs the tick.
- **Our values:** each source, "latest", an unweighed part, data beside an estimate, everything missing. A 0 for box, setup, mass or time is refused.
- **Advice:** never over 4 kg, also exactly at it; "already the best"; the sum of each gain checked against two full scores.
- **Flights:** Task 1, Task 2, both, a logged failure (0), **no `f8` result ("not logged" and the score if it succeeded, never 0)**, `to`, `land` and `det` not logged, missing values, a deleted entry.
- **Scenarios:** the same total after base values, log entries **and a rule limit** change; no draft version; over 4 kg refused.
- **Roles and audit:** every write with viewer, member, admin and signed out; events with `new_events`.
- **Starting numbers:** every row in order and within its bounds.
- **Constraints:** each broken once, on SQLite and PostgreSQL 17. Two admins changing `low` and `strong` at once, PostgreSQL only.
- **Pages:** query counts, origin words on every figure, snapshots at 390 and 1440 px in light and dark: empty, full, over the limit.

## Commits

1. Decisions, SPEC and the questions to the organisers.
2. `ScoreFormula`: table, import, copy, diff, the V7 row.
3. The formula as pure functions, with the worked example. No page.
4. Base values and estimates: tables, services, audit, starting numbers, the box measurement types.
5. Our values and the Score page with total and breakdown.
6. Improvement advice. **From here on it is a usable decision tool.**
7. Scenarios, flight simulation, Compare.
8. The field page: base values, edited by admins.
9. Design QA loop, README, DESIGN.md.

## What can wait

Left out of the first version, without losing the decision tool:
- editing the formula's coefficients in the browser: a new version gets them from its JSON file or its copy;
- editing a scenario (copy it instead), and more than 4 columns in Compare;
- the generator of random fields: its result would rest only on assumptions (Should in SPEC §10c). It adds "highest" values and four settings to `BaseValue` when it comes;
- charts, a CSV export, a history of the total over time;
- the box, setup and time measures in the architecture page's TPM table;
- advice that combines several steps, or that knows how mass changes speed;
- fields for a pole passed inside or a crash in the log.

## Questions for Tunay (my recommendation is always A)

- **Q1. The open points S1–S11.** A: use the readings in the table, mark the figures, and add S1, S2, S3 and S4 to the letter to the organisers, which is not sent yet. They matter most: S1 alone can move up to 10 points. B: the same readings, ask nobody.
- **Q2. Box size.** A: two measurement types, diameter and length, logged at a setup test, so it is data with a date and an author. The volume is that of a cylinder. B: one number typed in on the Score page, always an "estimate".
- **Q3. The active V7 gets its formula by a migration**, because the import refuses to touch an active version. A: yes; it adds one row per version and changes no rule or confirmation. B: a new version "V7b" by import; all confirmations start again.
- **Q4. The generator.** A: in this milestone, as commit 8, last. B: later; SPEC then changes from Must to Should.
- **Q5. The starting numbers** (field table above) are my judgement, not facts. A: start with them, all labelled "assumption", and you correct them on the page. B: you give me your numbers first.
- **Q6. The large number at the top** assumes that both tasks succeed. A: keep it, with that sentence under it. B: multiply by a chance of success that you enter; closer to reality, but one more guess.
- **Q7. Real values.** Would you ask a 2026 finalist team for its box size, empty mass, payload, times and drop distances? One answer is worth more than the whole generator. A: yes, I prepare the text. B: no.

## Review findings (schema-reviewer) and what changed

Reviewed on 2026-12-29. The sections above already include what was accepted.

**Changed**
1. A scenario keeps the limits it was judged by. In the draft, correcting a rule or activating 2027 would have changed old scenarios.
2. Scenarios only for active or archived versions, whose formula cannot change.
3. A 0 for box, setup, mass or time is refused by the database. The draft allowed it, and the page would have crashed on the division.
4. The number of teams in the generator was limited to 100. The generator has since left this milestone.
5. The formula reaches every version made from the V7 PDF, not only the active one.
6. Diff and activation notice a missing or changed formula; the import requires `score`.
7. The database checks the sums 30, 70 and 10, so a typing error in the migration cannot pass.
8. The copy takes all columns of the formula.
9. Base values are locked and checked per quantity, all rows together.
10. Audit events for the starting numbers and the measurement types; the formula is visible in Activity; deleting a scenario needs a reason.
11. Unique scenario names, required author, code lists checked by the database, and the meaning of `field` written down.
12. Saving a flight is now possible, as SPEC §10c asks.
13. Where each migration lives, and that `rules` never imports `score`.

**Not taken, or only in part, and why**
- *Storing the coefficients in each scenario too (about 20 rows):* not needed. The formula of an active or archived version has no way to change, so only the five limits are stored.
- *Distance 0 as a base value:* the presets and bounds stay above 0. A rival's 0 m can still be entered by hand in a scenario.

## Decisions (Tunay, 2026-12-29)

- **Q1, Q2, Q3, Q5, Q6, Q7:** answer A.
- **Q4:** answer B. The generator is not in this milestone, and SPEC §10c has it as a Should: its result would rest only on assumptions. Its settings and "highest" values go with it. The "lowest realistic" values that advice needs stay, and so does the page where admins edit base values.
- **The large number** is called "Total if both tasks succeed", never "expected total". Under it: which field, no penalties, and how many values come from data, estimates and assumptions.
- **Flight scores:** a result that was not logged is not a failure. Without an `f8` result the page shows "not logged" and what the flight would score if it succeeded. Only a logged failure gives 0. (Carried over to `to`, `land` and `det` in the same sense.)

These decisions are already in the sections above. The section "Questions" is left as it was asked.
