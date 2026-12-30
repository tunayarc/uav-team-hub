# Design system

Every page follows this file (CLAUDE.md, "Design"). It records the chosen direction, the tokens, the components, the layout on desktop and phone, and the rules for colour, character, motion and UX. The three directions it was chosen from are in `docs/design/README.md`. Screenshots of the result are in `docs/design/hub/`.

## 1. Direction

**A combination of the three proposals, chosen by the product owner in December 2026.**

- From *Mission report*: the top bar with two countdowns, and the phase bar of competition stages under it. This is the signature.
- From *Flight deck*: the collapsible left rail on desktop, and the "This week" test cards.
- From *Drawing set*: the title block in the corner of every main page.

**Character.** The hub reads as the team's mission clock and drawing set at once. The top of every page always says where the team stands: the next deadline, the days to the competition, where today falls among the stages. Below that, pages are calm, generous and confident. The type is very large and wide, the surfaces are quiet, and colour appears only when it means something. It should feel like a precise engineering tool with a sense of occasion, not an admin template.

**Minimal, stylish and fast (D36, D39).**

- Few borders, more whitespace. Surfaces are separated by tone (`--bg` and `--raised`), not by lines. Inputs and secondary buttons keep a hairline, because it says "you can type or press here".
- Rounded, consistently, from tokens: controls 12 px, cards 16 px, chips fully round.
- One clear focal point per screen. Remove anything that does not help a task.
- Fast: the budget in §10 is checked by the tests.

**Where the boldness goes.** It goes into two places only: the countdown numbers and the very wide page and day titles. Everything else stays quiet: no shadows on cards, neutral badges, magenta only for the one primary action and for active states.

## 2. Tokens

All tokens are CSS custom properties in `static/css/tokens.css`. That file is **generated**: do not edit it by hand. Change a theme in `docs/design/tokens.py`, then run:

```bash
python docs/design/tokens.py          # the current theme, "hub"
python docs/design/tokens.py mission-report   # e.g. switch the base to Mission report
```

The same run writes the favicon, `static/img/favicon.svg`: the logo mark (its path read from `templates/_icons.html`) in `--brand`, light or dark with the browser's scheme. A palette change therefore stays a tokens-only change, the favicon included; never edit the SVG by hand.

The script solves every meaning colour against the theme's surfaces. It refuses to write the file if any text colour is under 4.5:1 in either mode, or if button text on the brand colour is. `site.css` and the templates use only tokens, so a theme switch changes no page.

### Type

| Token | Value (hub) | Used for |
|---|---|---|
| `--font-display` | Archivo (variable width and weight) | page titles, day headings, section headings, countdowns, big numbers, title block values, dates and times |
| `--font-text` | Atkinson Hyperlegible Next | everything else |
| `--display-stretch` | 125 % | page titles, countdowns, the logo |
| `--tight-stretch` | 88 % | title block values, phase bar dates, times in tables |
| `--step--1` … `--step-5` | 13, 15, 16.5, 19, 24, 32 px, and `clamp(34px, 4.2vw, 56px)` | the type scale; body text is `--step-1` |

Why these typefaces:

- **Archivo** was designed for both headings and dense text and has a real width axis. At 125 % it gives the countdowns and page titles the "mission report" voice; at 88 % it fits title blocks and dates.
- **Atkinson Hyperlegible Next** was designed by the Braille Institute so that easily confused letters (I l 1, 0 O) stay distinct. That suits part numbers, parameter names and log text read on a phone in a hangar.
- Both are OFL-licensed, served from `static/fonts/`, and contain Turkish letters (ş ğ İ ı ç ö ü). Numbers use tabular figures everywhere (`font-variant-numeric: tabular-nums` on `body`).
- **Weights in use:** Archivo 600–800 at widths 88–125 %; Atkinson 400–700. The font files contain only these ranges (`docs/design/fonts.py`). Using a weight or width outside them means re-cutting the files and updating `FONT_FILES` in `tokens.py`.
- Italic (reasons on the timeline) is the browser's slanted Atkinson; no italic files are shipped.

### Surfaces and brand (hub theme)

| Token | Light | Dark | Role |
|---|---|---|---|
| `--bg` | #f4f5f7 | #0e1116 | page background |
| `--raised` | #ffffff | #161a21 | top bar, phase bar, panels, menus, the current item |
| `--ink` | #10141a | #e6ebf1 | text |
| `--muted` | #525c68 | #97a2b0 | secondary text (≥ 4.5:1) |
| `--line` | #dde1e7 | #262d37 | hairlines, dividers |
| `--edge` | #838b94 | #646d7a | form field boundaries: every input, select and textarea (≥ 3:1 on `--bg` and `--raised`, WCAG 1.4.11; `tokens.py` refuses less) |
| `--brand` | #b82390 | #ff6bcf | the one primary action and active states only |
| `--on-brand` | #ffffff | #0e1116 | text on a brand button |

**Brand: flight-director magenta.** On avionics displays magenta marks the active route: the thing to follow next. No meaning family uses it, it stays vivid in both modes, and it gives the team a colour of its own. It is never used for data. The other themes in `tokens.py` show how to change it.

Where magenta appears, and nowhere else:

- the **single primary button** of a view (`.btn.pri`: "Add a date", "Approve", "Search");
- **active states:** the current rail item's icon, the current tab, the "today" marker on the phase line, the focus ring, a landing mark (`:target`);
- the logo mark, and the plus of **New entry**, which is otherwise a plain button (D36).

Links are ink with a soft underline.

### Space, shape, motion

- Spacing: `--space-1` … `--space-8` = 4, 8, 12, 16, 24, 32, 48, 64 px.
- Shape: `--radius` 12 px (controls: buttons, inputs, menu items), `--radius-lg` 16 px (cards, panels, menus, an open timeline item, the title block), `--radius-sm` 6 px (small marks: layer tags, kbd, focus ring), `--radius-pill` (chips, badges, tags, the search box, filters). Never a raw radius in CSS.
- Widths: no page cap: the main area fills to the window's right edge (minus its 48 px padding) at every width, so the title block always sits at the right edge. `--measure` 72ch for running text, `--rail` 232 px (68 px collapsed). Content that can use the width does (card and result grids add columns, tables widen); prose, forms and the Activity timeline (measure + 16rem for its tag and time) keep their measure. Checked at 1280, 1440, 1536, 1691, 1920 and 2560 px by `test_desktop_fills_the_window`.
- Motion: `--fast` 120 ms, `--base` 180 ms, `--ease`. Nothing is longer than 200 ms (§8).

## 3. Colour families

Every colour means one thing. The four families never share a colour, and a colour never appears without a word.

| Family | Tokens | Shape on screen | Where |
|---|---|---|---|
| Arcadia layers | `--oa` `--sa` `--la` `--pa` (+ `-fill`) | square tag `.ly.ly-pa` with the code ("PA") | anything linked to the model: nodes, requirements, log entries, parts |
| Subteams | `--avionics` `--software` `--structures` `--aerodynamics` `--management` (+ `-fill`) | round dot `.subt` or monogram `.mono`, always with the name | people, ownership, log entries, "This week" cards |
| Status | `--pass` `--partial` `--fail` `--todo` (+ `-fill`) | icon plus word `.st.st-pass` (✓ ◐ ✕ ○) | test results, capability state, progress items |
| Brand | `--brand` | the primary button, active states, focus ring | the one primary action, and what is active (§2) |

- **Rule status:** Compliant is teal. At risk is red for eliminated, cannot fly, loses attempt, flight failed and task chain, violet for the rest. "Not confirmed fixed" (an open alert without proof either way) is violet, and so is an elimination risk that is not checked; other unchecked rules are grey (D71).
- **Status colours:** Passed is teal, Partial violet, Failed red, Not started grey. The layers keep the diagram's colours (OA orange, SA green, LA blue, PA yellow), so status cannot use green and yellow.
- **Text variants vs fills:** the plain token (e.g. `--sa`) is for coloured text, icons and dots on the page, solved per mode to ≥ 4.5:1 against `--bg` and `--raised`. The `-fill` token is a vivid background for tags and monograms. It is the same in both modes and carries `--on-fill` (#111316) at ≥ 4.8:1.
- **Kept apart by more than hue:** subteams are muted (deeper in light mode, paler in dark mode) and the signal colours are vivid. The closest pair from two families is ΔE 0.080 (OKLab), four times the just-noticeable difference.
- **Neutral things stay neutral.** Roles, account states (pending, deactivated, superuser), timeline tags, "Estimated" and "Official" are neutral pills. Pending uses an outline and a clock, and Estimated a dashed outline ("est." in tight places).
- **Errors** use the Failed red (the icon and the text): something failed. Success messages use the Passed teal tick.
- **Links** are ink with a soft underline that darkens on hover, inside data and outside it.

## 4. Layout

### Desktop (≥ 1181 px)

```
┌ top bar and phase line (raised, about 100 px) ─────────────────────────────────────┐
│ ✈ UAV Team Hub   [🔍 Search people, parts, log…  /]   Next deadline  Competition   [+ New entry N]  (TA) Name │
│                                                       41 days to go  T−277 days est.                 Admin    │
│ Next: İHA/SİHA decision · 41 days   |◆───◇───◇───○───○───○───○───○───○───○───○                       ⌄       │
├──────────┬─────────────────────────────────────────────────────────────────────────┤
│ rail     │  Page title (Archivo 125 %)                       ┌ title block ──────┐ │
│ ◈ Archit.│  Lead sentence in muted text.                     │ Project           │ │
│ ▤ Log    │                                                   │ Sheet  │ counts   │ │
│ …        │  Section heading  7                               │ Date              │ │
│ ⇤ Collap.│  content                                          └───────────────────┘ │
└──────────┴─────────────────────────────────────────────────────────────────────────┘
```

- **Top bar** (only the search box shrinks; nothing in it may overlap, tested from 320 to 1440 px. Up to 1400 px a countdown reads "Deadline · est." over "35 days"; up to 980 px the logo is its mark): logo, global search, the two countdowns side by side, the rule status light, "New entry" (members and admins), and the account button. The account button opens a menu with your page, password, Display (Device / Light / Dark) and sign out.
- **Phase bar:** under the top bar, full width: one thin line and one label. The chevron opens the full list. See §6.
- **Rail:** all sections in the order of `core/navigation.py`, with icon and label. A `minor` section (Glossary: read mostly in the first weeks) is not in the list but a small muted link at the foot, just above the collapse button; the Architecture page links to it beside "This layer in the books". The collapse button (or `[`) shrinks it to icons. The state is remembered in this browser (`localStorage`) and applied before the first paint. The active item gets a brand bar and brand icon.
- **Page header:** the page title (`h1`), an optional lead sentence, and the title block, aligned to the bottom right.
- Text is left-aligned everywhere. Nothing is centred except icons in buttons, and the layer diagram on its canvas when the canvas is wider than the drawing's 80rem cap (a drawing centred on its sheet).
- **Architecture page:**
  - Stacked while the content area is under 1416 px (a window under 1744 px, or 1580 px with the sidebar collapsed): the V-model, layer tabs, filter and diagram span the page; below them the details, elements and extras, with the progress rail (22rem) beside them.
  - Two columns once the content area reaches 1416 px (a container query on `.arch-c`, so a collapsed sidebar counts): the rail is a column beside everything, from the V-model down. 1416 px = a 1000 px diagram (labels at their drawn 13 px, the type floor) + 16 px canvas padding + 48 px gap + 22rem rail.
  - The diagram (80rem) and the V-model (62rem) keep a cap, so their labels never grow past body size; prose keeps `--measure`. Snapshots at 1280, 1440, 1536, 1691, 1920 and 2560 px.

### Tablet (761–1180 px)

The rail is always collapsed to icons, and the account button shows only the monogram. Below 981 px the search box becomes a search button, and the title block moves under the title.

### Phone (≤ 760 px, designed at 390 px)

```
┌──────────────────────────────────────┐
│ ✈ (🔍) Next deadline  Competition     │  ← sticky top bar
│        41 days to go  T−277 days est. │
│ |◆─◇─◇─○─○─○─○─○─○─○─○            ⌄  │  ← phase line: one button, opens the list
│ Next: İHA/SİHA decision · 41 days     │
├──────────────────────────────────────┤
│ Page title                            │
│ Sheet │ counts │ Date                 │  ← title block in one row
│ content                               │
│                        (+ New entry)  │  ← one tap, every page
├──────────────────────────────────────┤
│ ◈      ▤     ılı     ⬡      •••       │  ← tab bar
│ Arch.  Log   Tests  Inv.   More       │
└──────────────────────────────────────┘
```

- **Top bar:** shrinks to logo, search button (opens the Search page) the two countdowns and the rule status light, each 44 px tall. A countdown leaves out "Next", "to go" and, in "days left", "days"; "est." sits in its label. Below 360 px the logo gives way (the Architecture tab is the same link), so the countdowns never collide or clip down to 320 px. Only this bar is sticky (48 px); an item the page opens on (`#user-…`, `#date-…`, `#event-…`) lands 16 px below it.
- **Phase line:** the line and the chevron, with the "Next" label under them. The dots are too close for 44 px targets, so the whole line is one 44 px button (the chevron's) that opens the full list of dates as a vertical list; the dots only show where the team stands, and the tooltips are desktop-only.
- **Tab bar:** Architecture, Log, Tests, Inventory, and More. More opens a sheet with Rules, Score, Calendar, Team, Activity, Progress and, last, Glossary, then the account items and the Display switch. When a More page is open, More is highlighted.
- **New entry:** a floating raised button (magenta plus, ink word) above the tab bar on every page, for members and admins. It is the fastest route to a log entry (§7).
- Content is a single column. The timeline puts the day heading above its events; filters fold behind a "Filters" button. Nothing scrolls sideways.
- **Diagrams are pictures on a phone** (D52). A 1000-unit drawing at 390 px gives 10–15 px boxes, far under 44 px, so the layer diagram shows fit to width as an overview with no targets (hidden from screen readers), and the element list under it is the interactive view. The V-model is left out; the layer tabs, the one strip allowed to scroll sideways, carry the same links.
- **Tables become labelled blocks:** each row is a block, each cell with its column name above it (`data-label`). The ICD puts both sides of an interface on one line.

## 5. Components

| Component | Class | Notes |
|---|---|---|
| Button | `.btn`, `.btn.pri`, `.btn.sm`, `.btn.arm` | 42 px tall (34 px `sm`; both 44 px on a phone), `--radius`. Primary = brand fill, **one per view**. A plain `.btn` has a hairline. `arm` = a destructive action in red text. The label says what happens ("Approve", "Add date"). |
| New entry | `.btn.newentry`, `.fab` | A plain button with a magenta plus and the `N` key; on the phone a raised floating pill. Never brand-filled, because it is on every page and the page's own primary action comes first. |
| Panel | `.panel` | Raised surface, `--radius-lg`, no border, no shadow. Use it for forms and grouped content, not around every item. |
| Page header | `.pagehead` in `base.html` | Pages give `page_title`, optional `lead`, optional `sheet` and `sheet_counts`. |
| Title block | `.tblock` (`templates/_titleblock.html`) | Project, Sheet, the page's key counts, Date, on a quiet raised card with a fixed width (no layout shift); values in Archivo at 88 % width. Every main page has one. Counts are the 1–3 numbers that matter on that page. |
| Section heading | `h2.sect` with `<span class="n">` | The heading with its count beside it ("Active 7"). |
| Badge, tag | `.badge`, `.badge.pending`, `.badge.off`, `.tl-tag` | Neutral pill (`--radius-pill`), tinted, no border, for roles, states and the kind of a timeline event. |
| Estimated | `em.est`, `abbr.est` ("est.") | Dashed pill: "not confirmed yet". |
| Subteam | `.subt.sub-<code>` | Dot plus name. |
| Monogram | `.mono.sub-<code>` | Initials on the subteam fill; outlined when there is no subteam. |
| Layer tag | `.ly.ly-<layer>` | Square, vivid fill, dark ink, both modes. |
| Status | `.st.st-<status>` with icon `#i-<status>` | Icon plus word, never colour alone. |
| Person row | `.person-row` (`accounts/_person_row.html`) | Monogram, linked name, subteam, department, badges. The whole card is the name link's target; forms and disclosures on it sit above that link. For admins, an active card has a **Manage** disclosure; a pending card shows its **approval form open** (role and subteam, one Approve button) and keeps **Deactivate instead** apart in its own disclosure. |
| Date row | `.date-row` | Big date in Archivo, name, kind marker (● stage, ◆ team milestone), Estimated/Official, days. |
| Form | `.lf` | Label above the field, error below it in red (`p.ferr`, `role="alert"`), hint below that. Fields are 44 px tall. One primary button. **A failed form shows its error inside itself**, even after a redirect: the view flashes it for that form (`core.formerrors.flash_form_error`, D55), the template shows it with `{% ferr %}`, marks the field (`{% ferr_attrs %}`, `aria-invalid` and `aria-describedby`) and opens the disclosure that holds it (`{% ferr_open %}`). The page lands on the form's anchor and `site.js` moves focus to the marked field. The banner (`.msgs`) is for what happened ("Approved Deniz Koç."), never for an error in a form. |
| Log entry | `.tl-i` via `logbook/_entry.html` | A timeline item for one log entry: subteam dot, author, the title in semibold, result marks (`.st`), then the type tag (and **TR** when the text is Turkish). Opens in place to the rendered text, element chip, results, measurements, other values, author, dates, history, Edit and Delete. Entries are grouped by the date they happened, not the time they were typed. |
| Capability panel | `.caps` (`logbook/_capabilities.html`) | One raised tile per capability: the name (a link to the log filtered to it), the latest result as `.st`, and the date and entry of the last attempt. |
| This week cards | `.week` (`logbook/_week.html`) | Tests, passed, partial, failed, issues this week. A card is lit (`.lit`) only when it needs attention: failed, issues. Also the headline of the analysis page. |
| Entry form | `.entry-form` | Type chips (radio, 44 px), title, text, date; a **Test results and measurements** disclosure (a result select per capability, Flight, measurement rows); other values; **More details** (configuration, element, subteam, language). Rows are plain formset rows; `log.js` only adds "Add a row". |
| Analysis table | `.tbl.an` | One row per capability: S/P/F bar (`.sfp`, status fills, length relative to the most-tried capability) with the counts as text, rate, run, first success, last attempt, a **Verified** badge (`.badge.ver`). Labelled blocks on a phone. |
| Measurement types | `.mtypes` | A list of the registry with an admin "Change" disclosure per type and an "Add a measurement type" disclosure. |
| Messages | `[role=status] > .msgs .msg`, `.msg.error` | The live region wraps the list, so the list stays a list. After an action: what happened, in a few words ("Approved Deniz Koç."). A save that breaks a rule adds "This breaks a rule: take-off mass 4120 g, limit 4000 g.", one that mends it "Rule no longer broken: take-off mass." (`rules/middleware.py`). |
| Empty state | `.empty` | A raised card; says what is missing and what to do next. |
| Error page | `error.html` (`.errpage`), texts in `core/errors.py` | 400, 403, 404, 429, 500 and an outdated form. Stands alone: no navigation and no database query, so the light or dark theme follows the device. The error number, what happened, what to do now, one button to the start page. |
| Menu / sheet | `[popover].menu`, `.sheet` | Native popover: Escape and outside click close it. |
| Timeline | `audit/_timeline.html` (`.tl`), built by `audit/timeline.py` | See below. Used by Activity and person pages; the Project log will use it. |
| Dimension line | `p.dim` | A hairline with end ticks and a muted label in the middle, like a dimension on a drawing. Under each timeline day header, for its count. |
| Changes | `audit/_changes.html` (`dl.chg`) | Field label, then before (muted) → after, human values. A created record shows only the values. |
| Filters | `form.filters[data-auto]` | One compact row of round controls that applies itself on change (`site.js` swaps the parts named in `data-swap`). Without script an Apply button shows. After a change a `role="status"` line says how many are left ("2 parts"), read from `data-status` on `#results`; the results themselves are never a live region. On a phone: a "Filters" button with the count of active filters. |
| Tooltip | `.tip` inside a phase dot or the rule status light | Inverted (ink background), `--radius`, opens on hover, focus or tap, and towards the page when the dot is near an edge (`data-edge`). |
| "This week" cards | `.week` | Tests this week, passed, partial, failed, issues this week. On the log page and the overview from Milestone 4, built from real log data; hidden until the log exists. A card lights (`.lit`, top rule in its status colour) only when its number needs attention. |
| Tick | `.tick` | A step on the progress rail: one tap ticks it, with no confirmation (§7); the check draws itself in 180 ms (`.just`); while the tap is being saved the check shows faintly (the hover look) and the cursor says progress. A ticked step shows its date and person ("imported" for the prototype's ticks); unticking asks why. 26 px, 44 px on a phone. |
| V-model | `arch/_vmodel.html` (`.vmodel`) | Server-rendered SVG: the four design layers down the left in their layer colours (each links to its diagram, the current one with a heavy edge), the four verification phases up the right with `done/total` and a teal bar (each links to its phase on the rail). The arrows to and from "Build and code" run as elbows below the boxes and never cross a box or its text (`arch/page.py` `VM_ARROWS`, tested). Desktop and tablet only. |
| Layer tabs | `nav.ltabs` | Links with the layer tag and the first word of its name ("Operational"; the full name for screen readers); the current one has the brand underline and `aria-current`. At the end, at every width, a "Progress N %" link jumps to the rail. |
| Diagram | `#dia` (`static/js/arch.js` from `#dia-data`) | Every box in its layer colour (a `color-mix` of the layer fill and `--raised`), container frames lighter. Own work: a heavier ink edge. To be chosen and optional: dashed. A **progress tag** on the top edge (○ / ◐ / ✓ plus `done/total`, in the status colours). An **owner dot** (subteam colour) top right. The owner filter fades what does not match to 65 % (`.faded`; never `.dim`, which is the dimension line), so labels keep 4.5:1; the selected box has a brand outline, its flows turn ink with their labels, and the other boxes fade the same way while the other flows step back to 25 %. Boxes are links: Tab and Enter select, and the address follows. Without script the figure is hidden and the element list does its job. |
| Element list | `#elements` (`.els .el`) | Every element of the layer grouped by kind: name link (the whole row is its target, 44 px), state, owner subteam, progress tag. Outside the filter a row fades (muted text on an outline instead of the raised fill), never hidden. |
| Details card | `#details` (`.det`) | Cards side by side: the element (layer tag, name, progress, kind, description, requirement chips, flows), Traceability (chips to the layers above and below), Owner (subteam and person, a **Change the owner** disclosure for members), Open steps. With nothing selected: the layer summary and the allocation check (✓ or ✕ with the offending elements as chips). |
| Chip | `.chip` | A link to a model element or requirement: layer tag plus name in a neutral pill (44 px on a phone). |
| Progress rail | `#progress` (`progress/_rail.html`, `.prail`) | On desktop beside the details and elements, or a full-height right-hand column once the diagram beside it keeps 13 px labels (§4); a section after the model below 1181 px (More → Progress jumps to it). The overall percent in Archivo, a teal bar, then each phase: name, `done / total` (teal when complete), lead, its steps and its review gate (dashed rule, gate code in Archivo). **Add a step** at the end for members. |
| ICD table | `table.tbl.icd` | One row per interface: both sides as chips, the interface, its owner with a per-row **Change** disclosure for members. |
| Mass budget bar | `.panel.massbar` (`inventory/_massbar.html`) | The mass on the aircraft against the take-off limit of the active rulebook, which the hint names (without one: the mass and "No rulebook is active", no bar and no margin): the numbers in words large, then the margin, a neutral bar with a tick at the limit (`--fail-fill` and red text when over, with "Over" in words). While a part is not weighed it says "Mass: at least" and "Margin: at most", lists those parts, and never sounds better than it can be. Widths come from `--w` and `--lim`. |
| Part card | `.parts > .part` (`inventory/_card.html`) | One raised card per part type: category badge, name, manufacturer and mass, the first photo (4:3 box, lazy after the third), "To verify: …" as `.badge.pending` (a part in use only; while the mass is missing it is a link, `.verify`, to the part's Mass section), units by place, the document count. A part that is not in use has a muted name and says why. An own design's revision reads "Rev B", on the card and wherever the part is named. |
| Mass of a part | `#mass` on the part page | After the facts, before Units, in the style of Documents: "Not weighed yet." with **Add the mass**, or one row with the value, who entered it and when, the total on the aircraft ("2 on the aircraft: 2 × 210 g = 420 g") and **Change**. The only place to enter it, besides Add part. |
| Unit row | `.units > .unit-row` (`inventory/_unit.html`) | One raised row per physical unit: label and place, serial, cycles and notes, then the move form (place, an optional why, **Move**; it works without script) and **Edit** and **Delete** disclosures, each with its own errors (D55). On a phone the parts stack. |
| Photo gallery and upload | `.gallery`, `.lf.upload` | Used on the part page and in an open log entry. Thumbnails in a 4:3 grid, each linking to the full photo (no lightbox), with a **Delete** disclosure. The upload is a plain file field with a hint naming the formats and limits. |
| File field | `.lf input[type=file]` | The browser's own picker in the field's box, its button drawn as a small outline button (`::file-selector-button`). |
| Unsaved changes | `form[data-guard]` | A long form (Add part, Edit part) asks before the page is left with changes in it (`site.js`). |
| Part count | `.dia .ptag`, `.parts-n` | How many inventory part types a physical element has: a small neutral tag on the bottom edge of its box (the progress tag has the top edge) and the same words in the element list. Nothing is shown for none. |
| Component list | `.tbl.comp` | The parts in use, one table for On aircraft and one for Ground equipment, with a Download CSV button. On a phone each part is a labelled block in two columns. |
| Rule table | `.tbl.rt` (`rules/_table.html`) | One row per rule: the summary (the link), what a broken check found under it, the status as `.st`, how it is checked, the page. No card per rule. On a phone each row is the summary with its facts on one wrapping line. |
| Rule groups | `.rgroup`, `.rsec` | Elimination risks stand open and first, folded by section: one line per section with "N not checked" in violet, and its rules open in place. Broken and not confirmed rules are never folded; other outcomes, compliant rules and "Guide only" are `<details>` with their count. An outcome's heading carries its Turkish term, small and grey (`.tr`, `lang="tr"`, D42). The gap between any two groups is 36 px, open or closed. A filter shows one flat table instead. |
| Rule summary | `.week.rsum` | Broken, not confirmed fixed (only when there are any), not checked, compliant: each a link that filters. Broken lights red, not confirmed violet. Three across on a phone, two by two with four. |
| Check card | `.rchecks li.panel` | What the check found in large condensed figures, the data behind it as links (for a mass, each part with its grams, heaviest first), and for an open alert what is needed to close it. **Close as "Record corrected"** is a disclosure for admins, only when the service would accept it (D73). |
| Rule status light | `.lights` (`_rulelight.html`) | One link to the Rules page in the top bar: "Rules 2026 V7", then rules broken now (red), rules with an alert that is not confirmed fixed (violet, only when there are any) and elimination risks not checked, each an icon and a number; "could not run" when a check failed. Figures only up to 1600 px, without its label up to 1400 px; "–" without a rulebook; on a phone one 44 px button with the worst count. Its name for a screen reader is the same words in an `.sr` text, not an `aria-label`, so it always contains what is visible; the account button works the same way. A tooltip has the words on hover and keyboard focus; Escape hides it. Never green. The version stands beside "Rules" in the More sheet. |
| Rulebook versions | `.rvers`, `rules/version.html` | One card per version with its state as a badge and links to compare or copy. A version lists its rules by section in closed `.rgroup`s. |
| Old and new text | `.tbl.rdiff` (`rules/_changes.html`) | Field, before, now, side by side; labelled blocks on a phone. In the diff of two versions and under "Corrected on" on a rule page. |
| Name and text list | `.rlist` | A rule's name beside what is said about it: what gets weaker, which alerts close, rules added or removed. One column on a phone. |
| Rule form | `.ruleform`, `.rcheck` | One panel per automatic check that shows only the fields its kind has (`:has()`, no script). In the active version the kind and what it reads are disabled. |
| Rule banner | `.rbanner` (`_rulebanner.html`) | Under the phase bar, full width, not sticky, no close button: one line for each broken **eliminated** or **cannot fly** rule (D70), each line one link with icon, outcome in English and Turkish, value, limit, version and pages. A rule broken now is red on a quiet wash (`--fail` at 8 % on `--raised`, contrast tested) and comes first; "Not confirmed fixed" is violet on the plain surface. Three lines on a desktop, one on a phone, then "N more broken rules". Server-rendered (CLS 0), a named landmark before `<main>`, not `role="alert"`. |
| Score total | `.stotal`, `.bignum`, `.fieldsw` (`score/page.html`) | The one large number of the Score page, with what it assumes and how many values come from data, estimates and assumptions under it. "At least" while a value is missing; "No score" in red over the mass limit. `.fieldsw` are the links Weak / Typical / Strong, the current one ringed in the brand colour; a second row chooses the rulebook once two have a formula. |
| Score advice | `.sadvice`, `.adv` (`score/_advice.html`) | The three steps that gain the most: the gain large, the step, the formula before → after, and where ours and the others' values are from. The rest folded under "N more". Beside the total from 1181 px. |
| Scenarios and Compare | `.picks`, `.cmpbar`, `.tbl.cmp`, `.slinks` (`score/compare.html`, `scenario.html`, `scenario_form.html`) | Flights and scenarios as a list with a checkbox each, and one "Against" field for all columns. Compared columns are a table; "Item by item" is folded; on a phone each row is a labelled block. A logged failure and "over 4 kg" are the only red. A flight's total reads "Task points only" and a task it did not fly "Not flown". A scenario's page shows its total and everything it is made of (video, tasks, factor, penalties); deleting it is a `.manage` disclosure that asks why. The scenario form is one `.lf` panel with "Try" and "Save as scenario". |
| The field | `.tbl.ftab`, `.fvals` (`score/field.html`) | The base values as one compact table: a row per item with weak, typical, strong, lowest and step, and the status in words (with counts when an item mixes "assumption" and "calibrated"). "Sources" at the end of the row opens a second row under it (`:has()`, no script) with each number's status, source and who set it, and for an admin an **Edit** disclosure per number. On a phone each item is folded to its name, typical value and status. |
| Score values | `.svals`, `.tbl.sc`, `.sform` | Our values with their origin in words (data as muted text with a link to the entry or part, `.est` for an estimate or assumption, a badge for calibrated), the breakdown per task, and one form for every value without data. Breakdown, values and open questions fold as `.rgroup`; values open while something is missing. |
| Icons | `templates/_icons.html` | 24 px grid, 1.8 px strokes, `currentColor`. Use `<svg class="i"><use href="#i-name"/></svg>` with `aria-hidden="true"` next to a visible word. |

The `:target` rule marks the item a link or redirect lands on (`#user-12`, `#date-3`) with a light brand wash that fades in. After a change, redirect to the changed item's anchor, so the person sees what they just changed.

### Timeline

The way the hub shows history (D37): Activity, the person page, and later the Project log.

```
Today  Saturday 5 December
|─────────────────────────────── 4 events ───────────────────────────────|
○  • Tunay Arıcı approved Can Yıldız as Member · Software          (Approval)  20:33  ⌄
│
○  • Tunay Arıcı made Emre Aydın Admin                             (Role)      20:31  ⌄
│    Leads avionics from January                                     ← reason, muted italic

Yesterday  Friday 4 December
|─────────────────────────────── 9 events ───────────────────────────────|
○  System added Competition week on 8–13 Sep 2027                  (Calendar)  09:00  ⌄
```

- **Day header:** a full-width row above that day's events, on desktop and phone (from the Drawing set). The heading is large, in Archivo ("Today", "Yesterday", the weekday within a week, then "26 Nov"), with the full date muted on the same line ("Saturday 5 December"; the year only when it is not this year). Under it a **dimension line** (`p.dim`): a hairline with end ticks and the day's count in the middle ("4 events"; the Project log will say "entries"). The count is of records, so a merged item counts each of its events. Days are local days (Cyprus).
- **Inside a section** (the person page's History, later the Project log): include the component with `nested=True`. Day headings become `h3` under the section's `h2` and step down to `--step-2`, so a day never outranks the section it belongs to.
- **Events** use the full width under the header: the vertical line with a ring per item, the summary, the tag and the time column.
- **Summary, one line:** the actor once, as a subteam dot and name; the verb, the target in semibold and the rest of the sentence; a neutral tag; the time ("20:33"); the reason as one muted italic line. Human values only: "5 Dec, 20:33", labels instead of codes, no ISO strings, no monospace, no empty columns.
- **Merged events:** the same person on the same target within 2 minutes read as one sentence ("approved … as Member · Software"). "Approved by" is left out when it is the actor.
- **Open in place:** click, tap, Enter or Space opens the item (native `<details>`); again closes it. Open shows every field change (before → after), the reason, actor and target linked, the full date and time with its UTC offset, the IP for admins, a link to the event, and for merged items each record with its own time and changes.
- **Address:** `/activity/<id>/` opens the page that holds the event, with it open and focused.
- **Sentences** come from each app's phrase describer (`audit.targets.register_phrases`). A new action without one still reads, as "<actor> <action label>: <target>", but give it a sentence.

## 6. Phase bar and countdowns

The calendar is data (`deadlines.Deadline`), edited by admins on the Calendar page; see D32. The rules are in `deadlines/timeline.py`:

- **Done / current / upcoming:** a date is done once its last day has passed. The first date not done is *current*; the rest are *upcoming*. The bar advances by itself with today's date (local time, Cyprus).
- **Next deadline** = the current date, whatever its kind. It shows the days to its first day, or "days left" while a range is underway.
- **Competition** = the last competition stage on the calendar (Competition week): "T−N days" to its first day, "Now" while it runs. After that it disappears.
- **Collapsed (default):** one thin line. Done part solid ink, the rest muted; a small magenta "today" marker; dots evenly spaced (so stages a week apart never collide on a phone), the today marker placed between them in proportion to the days. The only text is the next date: "Next: İHA/SİHA decision · 41 days".
- **Markers:** ● circle = competition stage, ◆ diamond = team milestone. Done markers are filled ink; the current one is a thick ink ring.
- **Tooltip:** hovering, focusing or tapping a dot shows its name, dates and time of day, Estimated or Official, and the days left or ago.
- **Keyboard:** the dots are one tab stop (a roving tabindex). Tab lands on the dot for now (the current date, else the next one); the arrow keys, Home and End move along the line and show each tooltip. On a phone the dots are out of the tab order: the phase-line button is the stop. Without JavaScript every dot is its own stop.
- **Expanded:** the chevron at the right end opens every date with its name, "est." pill and days, with more space, and a link to the Calendar. On a desktop each date is a column and its texts wrap inside it, down to the phone list at 760 px; no two labels may touch (tested from 800 to 1920 px). The choice is remembered in this browser (`localStorage`, applied before paint, like the rail).
- **Estimated dates** carry "est." in the countdowns and the expanded list, and "Estimated" in the tooltip and on the Calendar, until an admin marks them Official.
- **Time of day (optional):** a competition stage's time is Turkish time, as TEKNOFEST publishes it; a team milestone's is local time. When the clocks differ (Cyprus winter), both are shown: "23:59 Turkish time (22:59 Cyprus time)" (D35).

## 7. UX rules (every milestone)

1. **The frequent tasks take the fewest steps.**
   - Add a log entry from a phone in under 30 seconds: one tap on New entry from any page. The form opens with today's date, the last-used type and the person's subteam already filled in, and saving needs only a title.
   - Tick a progress item with one tap: no confirmation dialog. Only unticking asks for a reason.
   - Count the taps for each new feature, and write the count in the commit message when it is a frequent task.
2. **One global search** for parts, log entries, requirements and people (`core/search.py`). Each milestone adds its content as a group. Matching is Turkish-folded (`core/text.py`), so "arici" finds "Arıcı".
3. **Empty states and errors say what to do next.** An error is shown next to the field it is about, where the page lands and focus goes (§5, Form).
   - An empty state names what is missing and the action that fills it, with the button when the person may act.
   - An error says what is wrong and how to fix it, next to the field ("The last day cannot be before the first day."). It never says only "Invalid".
4. **Keyboard:**
   - `/` focuses search.
   - `N` opens a new log entry.
   - `[` collapses or expands the rail.
   - Escape closes menus and tooltips.
   - Enter or Space opens and closes a timeline item.
   - New frequent actions get a key, shown as `<kbd>` on the button and listed here.
5. **Focus is always visible:** a 2 px brand outline (`:focus-visible`). Never remove it.
6. **Nothing scrolls sideways** at any width from 320 px up. Tables become labelled blocks on a phone, and long words wrap (`overflow-wrap: anywhere` for emails and ids). The only exception is a tab strip inside a page, which may scroll with a fade at its edge.
7. **Touch targets** are at least 44 × 44 px on a phone: a rule, checked for every page at 320 and 390 px. Buttons, disclosures (`summary`), filter fields and checkbox rows grow to 44 px, and nothing may sit on top of a control; a link that stands alone (not inside a sentence) gets a 44 × 44 px box (`.go`, and the links of an open timeline event); a card whose name is a link is the link's target as a whole (`.person-row`). Links inside a sentence are the only exception (WCAG 2.5.8).
8. **Server truth:** hiding a button is never the permission check (CLAUDE.md rule 5).

## 8. Character, copy and motion

**Copy.**

- Short, plain, friendly, in sentence case.
- Name things the way the team says them ("New entry", "Add a date", "Almost in").
- A button says what it does, and the message after it uses the same verb ("Approve" → "Approved Deniz Koç.").
- No exclamation marks. No apologies in errors. No filler ("Please note that…").
- Numbers are set large when they matter (countdowns, counts beside headings).
- **Dates and times** (`core/dates.py`, filters `human` and `full_time`): "5 Dec, 20:33" in lists (the year only when it is not this year), "Saturday 5 December 2026, 20:33 (UTC+2)" in full, ranges as "9–16 Mar 2027". Always local time (Cyprus, D35). Never ISO strings or monospace in the UI.

**Delight, where it fits.**

- The countdown ticks over at midnight.
- A stage turns done by itself.
- The item you just changed is marked when the page comes back.
- A tick draws itself.
- A capability reaching "verified" lights its card.

Never confetti, mascots, sounds or anything childish.

**Motion.**

- Motion only answers an action: opening a menu or tooltip, opening a timeline item, landing on a changed item, ticking.
- Nothing moves on its own, and nothing loops.
- Only `transform` and `opacity` are animated (popovers may also keep `display` and `overlay` during their exit). Layout properties never are: the rail collapses instantly.
- Every transition is 200 ms or less (`--fast` 120 ms, `--base` 180 ms).
- Motion never delays the task: no entrance animations on page load, no waiting for an animation before input works.
- `prefers-reduced-motion: reduce` turns off all transitions and animations (`site.css`, last block).

**Theme.**

- The site follows the device (`prefers-color-scheme`) until the person picks Light or Dark in the account menu.
- The choice is stored on the account (`User.theme`, D31) and rendered by the server as `data-theme` on `<html>`, so there is no flash.
- Both modes are designed. Check every new page in both.

## 9. Checklist for a new page

- [ ] Extends `base.html`; sets `page_title`, a `lead` if useful, and `sheet_counts` for the title block.
- [ ] Uses only tokens and the components above. Any new component is added to §5 in the same commit.
- [ ] Colour only from a meaning family, and always with a word. Brand only for the one primary action and active states.
- [ ] One focal point; no border where tone or space separates; radii from tokens.
- [ ] Empty state and error messages written (§7.3).
- [ ] The frequent task on the page counted in taps; a keyboard shortcut added if it is frequent.
- [ ] Screenshots checked at 1440 px and 390 px, in light and dark. Nothing scrolls sideways, and focus is visible.
- [ ] Motion ≤ 200 ms, transform and opacity only, none on load, none with reduced motion.
- [ ] Works before any script runs; nothing changes size when the fonts arrive (§10).
- [ ] History shown with the timeline component, not a table.

## 10. Performance budget

Checked on every test run by `core/tests/test_budget.py` (D39). A change that breaks it does not ship.

| Rule | Limit | Now |
|---|---|---|
| JavaScript | No framework, no build step: `static/js/site.js` on every page, `static/js/arch.js` on the Architecture page only | 2 files |
| CSS + JS, gzipped | under 100 KB | about 24 KB on the Architecture page, 20 to 22 KB elsewhere |
| Fonts | at most 2 families; latin and latin-ext subsets; only the weights and widths used; under 160 KB for all files | 2 families, 4 files, 147 KB (the latin-ext files load only when the page has such letters) |
| Font loading | the latin files and Atkinson's latin-ext file (Turkish letters in body text) preloaded in `base.html`; `font-display: swap`; a metric-matched Arial fallback per family | yes |
| Layout shift on load | none: no box may size itself to text that changes when the fonts arrive (fixed widths for the logo, countdowns, "Next" label, title block) | CLS 0 in most cold loads, at most 0.003 |
| Without JavaScript | every page usable: links, forms, tooltips on hover and focus, `<details>` for opening items, an Apply button for filters | yes |
| Motion | transform and opacity only, ≤ 200 ms, off with reduced motion | yes |

To re-cut the fonts after a weight or width change: `docs/design/fonts.py` (needs fontTools and brotli in a throwaway environment; not a project dependency). It also prints the fallback metrics for `FALLBACKS` in `tokens.py`.
