# Design system

Every page follows this file (CLAUDE.md, "Design"). It records the chosen direction, the tokens, the components, the layout on desktop and phone, and the rules for colour, character, motion and UX. The three directions it was chosen from are in `docs/design/README.md`. Screenshots of the result are in `docs/design/hub/`.

## 1. Direction

**A combination of the three proposals, chosen by the product owner in December 2026.**

- From *Mission report*: the top bar with two countdowns, and the phase bar of competition stages under it. This is the signature.
- From *Flight deck*: the collapsible left rail on desktop, and the "This week" test cards.
- From *Drawing set*: the title block in the corner of every main page.

**Character.** The hub reads as the team's mission clock and drawing set at once. The top of every page always says where the team stands: the next deadline, the days to the competition, the stage the competition is in. Below that, pages are calm, generous and confident. The type is very large and wide, the surfaces are quiet, and colour appears only when it means something. It should feel like a precise engineering tool with a sense of occasion, not an admin template.

**Where the boldness goes.** It goes into two places only: the countdown numbers and the phase bar, and the very wide page titles. Everything else stays quiet: no shadows on cards, few borders, neutral badges.

## 2. Tokens

All tokens are CSS custom properties in `static/css/tokens.css`. That file is **generated**: do not edit it by hand. Change a theme in `docs/design/tokens.py`, then run:

```bash
python docs/design/tokens.py          # the current theme, "hub"
python docs/design/tokens.py mission-report   # e.g. switch the base to Mission report
```

The script solves every meaning colour against the theme's surfaces. It refuses to write the file if any text colour is under 4.5:1 in either mode, or if button text on the brand colour is. `site.css` and the templates use only tokens, so a theme switch changes no page.

### Type

| Token | Value (hub) | Used for |
|---|---|---|
| `--font-display` | Archivo (variable width and weight) | page titles, section headings, countdowns, big numbers, title block values, dates |
| `--font-text` | Atkinson Hyperlegible Next | everything else |
| `--display-stretch` | 125 % | page titles, countdowns, the logo |
| `--tight-stretch` | 88 % | title block values, phase bar dates, times in tables |
| `--step--1` … `--step-5` | 13, 15, 16.5, 19, 24, 32 px, and `clamp(34px, 4.2vw, 56px)` | the type scale; body text is `--step-1` |

Why these typefaces:

- **Archivo** was designed for both headings and dense text and has a real width axis. At 125 % it gives the countdowns and page titles the "mission report" voice; at 88 % it fits title blocks and dates.
- **Atkinson Hyperlegible Next** was designed by the Braille Institute so that easily confused letters (I l 1, 0 O) stay distinct. That suits part numbers, parameter names and log text read on a phone in a hangar.
- Both are OFL-licensed, served from `static/fonts/`, and contain Turkish letters (ş ğ İ ı ç ö ü). Numbers use tabular figures everywhere (`font-variant-numeric: tabular-nums` on `body`).

### Surfaces and brand (hub theme)

| Token | Light | Dark | Role |
|---|---|---|---|
| `--bg` | #f4f5f7 | #0e1116 | page background |
| `--raised` | #ffffff | #161a21 | top bar, phase bar, panels, menus, the current item |
| `--ink` | #10141a | #e6ebf1 | text |
| `--muted` | #525c68 | #97a2b0 | secondary text (≥ 4.5:1) |
| `--line` | #dde1e7 | #262d37 | hairlines, input borders |
| `--brand` | #b82390 | #ff6bcf | actions and links only |
| `--on-brand` | #ffffff | #0e1116 | text on a brand button |

**Brand: flight-director magenta.** On avionics displays magenta marks the active route: the thing to follow next. No meaning family uses it, it stays vivid in both modes, and it gives the team a colour of its own. It is never used for data. The other themes in `tokens.py` show how to change it.

### Space, shape, motion

- Spacing: `--space-1` … `--space-8` = 4, 8, 12, 16, 24, 32, 48, 64 px.
- Shape: `--radius` 8 px (controls), `--radius-lg` 14 px (panels, rows). The title block has square corners on purpose.
- Widths: `--page-max` 1320 px, `--measure` 72ch for running text, `--rail` 232 px (68 px collapsed).
- Motion: `--fast` 120 ms, `--base` 180 ms, `--ease`. Nothing is longer than 200 ms (§8).

## 3. Colour families

Every colour means one thing. The four families never share a colour, and a colour never appears without a word.

| Family | Tokens | Shape on screen | Where |
|---|---|---|---|
| Arcadia layers | `--oa` `--sa` `--la` `--pa` (+ `-fill`) | square tag `.ly.ly-pa` with the code ("PA") | anything linked to the model: nodes, requirements, log entries, parts |
| Subteams | `--avionics` `--software` `--structures` `--aerodynamics` `--management` (+ `-fill`) | round dot `.subt` or monogram `.mono`, always with the name | people, ownership, log entries, "This week" cards |
| Status | `--pass` `--partial` `--fail` `--todo` (+ `-fill`) | icon plus word `.st.st-pass` (✓ ◐ ✕ ○) | test results, capability state, progress items |
| Brand | `--brand` | buttons, links, focus ring, the active rail item | actions only |

- **Status colours:** Passed is teal, Partial violet, Failed red, Not started grey. The layers keep the diagram's colours (OA orange, SA green, LA blue, PA yellow), so status cannot use green and yellow.
- **Text variants vs fills:** the plain token (e.g. `--sa`) is for coloured text, icons and dots on the page, solved per mode to ≥ 4.5:1 against `--bg` and `--raised`. The `-fill` token is a vivid background for tags and monograms. It is the same in both modes and carries `--on-fill` (#111316) at ≥ 4.8:1.
- **Kept apart by more than hue:** subteams are muted (deeper in light mode, paler in dark mode) and the signal colours are vivid. The closest pair from two families is ΔE 0.080 (OKLab), four times the just-noticeable difference.
- **Neutral things stay neutral.** Roles, account states (pending, deactivated, superuser), "Estimated" and "Official" are neutral badges. Pending uses a dashed outline and a clock, and Estimated a dashed outline.
- **Errors** use the Failed red (text, and the left rule of an error message): something failed. Success messages use the Passed teal rule and tick.
- **Links inside data** (names in tables, facts) are ink with an underline, and turn brand on hover. Standalone links and buttons are brand.

## 4. Layout

### Desktop (≥ 1181 px)

```
┌ top bar (raised) ──────────────────────────────────────────────────────────────────┐
│ ✈ UAV Team Hub   [🔍 Search people, parts, log…  /]   Next deadline │ Competition   [+ New entry N]  (TA) Name │
│                                                       41 days to go │ T−277 days                    Admin    │
│                                                       İHA/SİHA dec. │ 8–13 Sep 2027 [Estimated]              │
├ phase bar (raised) ───────────────────────────────────────────────────────────────┤
│ ◆━━━━━━━━◇────────○────────○────────○────────○────────○───── … ─────○              │
│ 15 Jan    12 Feb   28 Feb est. 9–16 Mar est.  …                       8–13 Sep est.  │
│ İHA/SİHA… Prelim…  Application Project Pres…                          Competition…   │
│ readout: Team milestone: İHA/SİHA decision, 15 Jan 2027, in 41 days                │
├──────────┬─────────────────────────────────────────────────────────────────────────┤
│ rail     │  Page title (Archivo 125 %)                       ┌ title block ──────┐ │
│ ◈ Archit.│  Lead sentence in muted text.                     │ Project           │ │
│ ▤ Log    │                                                   │ Sheet  │ counts   │ │
│ …        │  Section heading  7                               │ Date              │ │
│ ⇤ Collap.│  content                                          └───────────────────┘ │
└──────────┴─────────────────────────────────────────────────────────────────────────┘
```

- **Top bar:** logo, global search, the two countdowns side by side, "New entry" (members and admins), and the account button. The account button opens a menu with your page, password, Display (Device / Light / Dark) and sign out.
- **Phase bar:** under the top bar, full width. See §6.
- **Rail:** all sections in the order of `core/navigation.py`, with icon and label. The collapse button (or `[`) shrinks it to icons. The state is remembered in this browser (`localStorage`) and applied before the first paint. The active item gets a brand bar and brand icon.
- **Page header:** the page title (`h1`), an optional lead sentence, and the title block, aligned to the bottom right.
- Text is left-aligned everywhere. Nothing is centred except icons in buttons.

### Tablet (761–1180 px)

The rail is always collapsed to icons, and the account button shows only the monogram. Below 981 px the search box becomes a search button, and the title block moves under the title.

### Phone (≤ 760 px, designed at 390 px)

```
┌──────────────────────────────────────┐
│ ✈ (🔍) Next deadline │ Competition    │  ← sticky top bar
│        41 days to go │ T−277 days     │
│        İHA/SİHA dec. │ 8–13 Sep 2027  │
│ ◆─◇─○─○─○─○─○─○─○─○                   │  ← compact phase strip (tap a stage)
│ Team milestone: İHA/SİHA decision, … │  ← readout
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

- **Top bar:** shrinks to logo, the two countdowns and a search button that opens the Search page. "Estimated" tags are left out here; the Calendar and the readout keep them.
- **Phase strip:** markers only. Tapping a stage writes its name, dates, status and days into the readout line.
- **Tab bar:** Architecture, Log, Tests, Inventory, and More. More opens a sheet with Glossary, Calendar, Team and Activity, then the account items and the Display switch. When a More page is open, More is highlighted.
- **New entry:** a floating button above the tab bar on every page, for members and admins. It is the fastest route to a log entry (§7).
- Content is a single column. Tables become labelled blocks, so nothing scrolls sideways.

## 5. Components

| Component | Class | Notes |
|---|---|---|
| Button | `.btn`, `.btn.pri`, `.btn.sm`, `.btn.arm` | 42 px tall (34 px `sm`). Primary = brand fill, one per view. `arm` = a destructive action in red text. The label says what happens ("Approve", "Add date"). |
| Panel | `.panel` | Raised surface, `--radius-lg`, no border, no shadow. Use it for forms and grouped content, not around every item. |
| Page header | `.pagehead` in `base.html` | Pages give `page_title`, optional `lead`, optional `sheet` and `sheet_counts`. |
| Title block | `.tblock` (`templates/_titleblock.html`) | Project, Sheet, the page's key counts, Date. Drawn with 1 px ink lines, square corners, values in Archivo at 88 % width. Every main page has one. Counts are the 1–3 numbers that matter on that page. |
| Section heading | `h2.sect` with `<span class="n">` | The heading with its count beside it ("Active 7"). |
| Badge | `.badge`, `.badge.pending`, `.badge.off` | Neutral pill for roles and states. |
| Estimated | `em.est` / `abbr` in the phase bar | Dashed outline: "not confirmed yet". |
| Subteam | `.subt.sub-<code>` | Dot plus name. |
| Monogram | `.mono.sub-<code>` | Initials on the subteam fill; outlined when there is no subteam. |
| Layer tag | `.ly.ly-<layer>` | Square, vivid fill, dark ink, both modes. |
| Status | `.st.st-<status>` with icon `#i-<status>` | Icon plus word, never colour alone. |
| Person row | `.person-row` (`accounts/_person_row.html`) | Monogram, linked name, subteam, department, badges. |
| Date row | `.date-row` | Big date in Archivo, name, kind marker (● stage, ◆ team milestone), Estimated/Official, days. |
| Form | `.lf` | Label above the field, error below it in red, hint below that. Fields are 44 px tall. One primary button. |
| Messages | `.msgs .msg`, `.msg.error` | After an action: what happened, in a few words ("Approved Deniz Koç."). |
| Empty state | `.empty` | Dashed outline; says what is missing and what to do next. |
| Menu / sheet | `[popover].menu`, `.sheet` | Native popover: Escape and outside click close it. |
| Event table | `table.events` | Hairline rows, ink header rule; labelled blocks on a phone. |
| "This week" cards | `.week` | Tests this week, passed, partial, failed, open decisions. On the log page and the overview from Milestone 4, built from real log data; hidden until the log exists. A card lights (`.lit`, top rule in its status colour) only when its number needs attention. |
| Tick | `.tick` | Progress items (Milestone 3): the check draws itself in 180 ms when ticked. |
| Icons | `templates/_icons.html` | 24 px grid, 1.8 px strokes, `currentColor`. Use `<svg class="i"><use href="#i-name"/></svg>` with `aria-hidden="true"` next to a visible word. |

The `:target` rule marks the item a link or redirect lands on (`#user-12`, `#date-3`) with a brand rule and a light brand wash. After a change, redirect to the changed item's anchor, so the person sees what they just changed.

## 6. Phase bar and countdowns

The calendar is data (`deadlines.Deadline`), edited by admins on the Calendar page; see D32. The rules are in `deadlines/timeline.py`:

- **Done / current / upcoming:** a date is done once its last day has passed. The first date not done is *current*; the rest are *upcoming*. The bar advances by itself with today's date (Istanbul).
- **Next deadline** = the current date, whatever its kind. It shows the days to its first day, or "days left" while a range is underway.
- **Competition** = the last competition stage on the calendar (Competition week): "T−N days" to its first day, "Now" while it runs. After that it disappears.
- **Markers:** ● circle = competition stage, ◆ diamond = team milestone. Done markers are filled ink; the current one is a thick ink ring and its name is bold.
- **Estimated dates** carry "est." in the bar and "Estimated" (dashed tag) in the countdowns, the readout and the Calendar, until an admin marks them Official.
- **Readout:** hovering, focusing or tapping a stage writes "Name, dates (estimated), in N days" into the line under the bar. By default it shows the next deadline.

## 7. UX rules (every milestone)

1. **The frequent tasks take the fewest steps.**
   - Add a log entry from a phone in under 30 seconds: one tap on New entry from any page. The form opens with today's date, the last-used type and the person's subteam already filled in, and saving needs only a title.
   - Tick a progress item with one tap: no confirmation dialog. Only unticking asks for a reason.
   - Count the taps for each new feature, and write the count in the commit message when it is a frequent task.
2. **One global search** for parts, log entries, requirements and people (`core/search.py`). Each milestone adds its content as a group. Matching is Turkish-folded (`core/text.py`), so "arici" finds "Arıcı".
3. **Empty states and errors say what to do next.**
   - An empty state names what is missing and the action that fills it, with the button when the person may act.
   - An error says what is wrong and how to fix it, next to the field ("The last day cannot be before the first day."). It never says only "Invalid".
4. **Keyboard:**
   - `/` focuses search.
   - `N` opens a new log entry.
   - `[` collapses or expands the rail.
   - Escape closes menus.
   - New frequent actions get a key, shown as `<kbd>` on the button and listed here.
5. **Focus is always visible:** a 2 px brand outline (`:focus-visible`). Never remove it.
6. **Nothing scrolls sideways** at any width from 320 px up. Tables become labelled blocks on a phone, and long words wrap (`overflow-wrap: anywhere` for emails and ids). The only exception is a tab strip inside a page, which may scroll with a fade at its edge.
7. **Touch targets** are at least 44 px tall on a phone.
8. **Server truth:** hiding a button is never the permission check (CLAUDE.md rule 5).

## 8. Character, copy and motion

**Copy.**

- Short, plain, friendly, in sentence case.
- Name things the way the team says them ("New entry", "Add a date", "Almost in").
- A button says what it does, and the message after it uses the same verb ("Approve" → "Approved Deniz Koç.").
- No exclamation marks. No apologies in errors. No filler ("Please note that…").
- Numbers are set large when they matter (countdowns, counts beside headings).

**Delight, where it fits.**

- The countdown ticks over at midnight.
- A stage turns done by itself.
- The item you just changed is marked when the page comes back.
- A tick draws itself.
- A capability reaching "verified" lights its card.

Never confetti, mascots, sounds or anything childish.

**Motion.**

- Motion only answers an action: opening a menu, landing on a changed item, ticking, collapsing the rail.
- Nothing moves on its own, and nothing loops.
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
- [ ] Colour only from a meaning family, and always with a word. Brand only for actions and links.
- [ ] Empty state and error messages written (§7.3).
- [ ] The frequent task on the page counted in taps; a keyboard shortcut added if it is frequent.
- [ ] Screenshots checked at 1440 px and 390 px, in light and dark. Nothing scrolls sideways, and focus is visible.
- [ ] Motion ≤ 200 ms, none on load, none with reduced motion.
