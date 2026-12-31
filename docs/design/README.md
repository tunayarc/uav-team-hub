# Design directions

**Decided (D30):** a combination of all three, written up in [`docs/DESIGN.md`](../DESIGN.md); screenshots of the result are in `hub/`. The three proposals below are kept for reference.

Three directions for the team hub's own look, each shown on the same two pages (Team and a
sample Project log) at desktop width and at 390 px, in dark and light mode, plus its palette.
All people and log entries are invented. The countdown date in *Mission report* is a sample.

The HTML is in each folder (`team.html`, `log.html`, `palette.html`; add `?mode=dark` or
`?mode=light`). Rebuild with `python build.py` and re-render with `./shoot.sh`.

## Shared by all three: the colour system

Every colour means one thing, and the four families never share a colour:

| Family | Colours | Shape on screen |
|---|---|---|
| Arcadia layers | OA orange, SA green, LA blue, PA yellow, as in the diagram | square tag ("PA") on every linked element |
| Subteams | Avionics, Software, Structures, Aero, Management (muted tones) | round dot and monogram next to people |
| Status | Passed, Partial, Failed; Not started is neutral grey | icon plus word (✓ ◐ ✕ ○) |
| Brand | one per direction | buttons and links only |

- **Contrast:** every colour reaches at least 4.5:1 (WCAG AA for text) in both modes. `palette.py` computes each colour and its ratio, and `build.py` refuses to build if any falls short. The numbers are printed on each palette sheet.
- **Distinctness:** thirteen colours cannot all be far apart by hue alone, so the families also differ in lightness. Subteams are deeper in light mode and paler in dark mode than the signal colours. The closest pair from two different families is still 3 to 4 times the just-noticeable difference (ΔE 0.068 to 0.084 in OKLab).
- **Never colour alone:** a colour always comes with a word and a shape, so nothing depends on colour vision.
- **Chips:** layer, subteam and status chips use a vivid fill with dark text, identical in both modes. A yellow PA tag stays yellow even in light mode.

## A. Drawing set

| | Dark | Light |
|---|---|---|
| Team | ![](drawing-set/team-desktop-dark.png) | ![](drawing-set/team-desktop-light.png) |
| Project log | ![](drawing-set/log-desktop-dark.png) | ![](drawing-set/log-desktop-light.png) |

Phone, 390 px: ![](drawing-set/phone-390.png) Palette: ![](drawing-set/palette.png)

**Character:** every page is a sheet of the team's drawing set. Condensed technical lettering (Barlow, after road-sign and DIN lettering), a faint drafting grid behind the page title, and lots of white space between ruled lines. Precise, calm, quietly nerdy.
**Signature:** the title block in the corner of each page (sheet, drawn by, date, changes this week). Group headings carry dimension lines ("|— 2 people —|").
**Brand:** drafting cyan, after the non-photo-blue pencil.
**Delight:** a tick draws itself like a pen stroke. A saved entry gets a brief cyan wash. An approved newcomer's monogram fills with their subteam colour.

## B. Flight deck

| | Dark | Light ("day mode") |
|---|---|---|
| Team | ![](flight-deck/team-desktop-dark.png) | ![](flight-deck/team-desktop-light.png) |
| Project log | ![](flight-deck/log-desktop-dark.png) | ![](flight-deck/log-desktop-light.png) |

Phone, 390 px: ![](flight-deck/phone-390.png) Palette: ![](flight-deck/palette.png)

**Character:** a calm glass cockpit. Dark by default, with a light day mode. A side rail like a display's soft keys, and quiet panels instead of boxes. Squared Saira for headings and numbers; Atkinson Hyperlegible, designed for legibility, for reading.
**Signature:** the annunciator strip at the top of each page. Unlit cells are counts. A cell lights in its status colour, with a small lamp, when something needs attention: an approval pending, a failed test.
**Brand:** flight-director magenta, the colour of the active route on an avionics display.
**Delight:** a lamp lights in about 120 ms when a capability reaches "verified". Crew tiles carry a subteam colour stripe. Times are set in a mono face with a slashed zero.

## C. Mission report

| | Dark | Light |
|---|---|---|
| Team | ![](mission-report/team-desktop-dark.png) | ![](mission-report/team-desktop-light.png) |
| Project log | ![](mission-report/log-desktop-dark.png) | ![](mission-report/log-desktop-light.png) |

Phone, 390 px: ![](mission-report/phone-390.png) Palette: ![](mission-report/palette.png)

**Character:** a confident technical report. Very large, wide headings (Archivo at 125 % width) against a plain reading face, wide margins, and big numbers. The most editorial of the three, and the closest to the paper the project ends in.
**Signature:** the header counts down to the competition (T−212) above a strip of project phases with the current one marked. The log runs down a timeline spine.
**Brand:** report ink (deep navy, pale in dark mode). Colour on the page is left to meaning.
**Delight:** a new entry drops onto the spine with a short slide. The countdown ticks over at midnight. Each subteam's count is set in its own colour.

## Common to all three

- **Fast tasks:** "New entry" is one tap. On phones it is a button pinned to the bottom of the screen, and `N` opens it on a keyboard. One search box covers parts, log entries, requirements and people (`/` focuses it).
- **Short copy:** "Deniz Koç wants to join", "Saved. Press N for another entry."
- **Motion:** 200 ms or less, only in answer to an action, and none at all with `prefers-reduced-motion`.
- **Focus:** the focus ring is visible and drawn in the brand colour.
- **Layout:** nothing scrolls sideways except the tab strip, which fades at its right edge on narrow screens.
- **Fonts:** all are OFL-licensed, served locally, and include Turkish letters (ş ğ İ ı). B612, the Airbus cockpit font, was ruled out because it lacks ş, ğ and İ.

## Design tools

The design QA loop in `CLAUDE.md` uses Claude Code skills and plugins. Two skills are vendored in `.claude/skills/` (`web-design-guidelines` from vercel-labs/agent-skills, `webapp-testing` from anthropics/skills); `skills-lock.json` records their source commit and hash. To update them, run `npx skills update` and copy the result from `.agents/skills/` into `.claude/skills/` (`.agents/` is ignored). Impeccable's settings are in `.impeccable/config.json` (its hook is off) and its product context in `PRODUCT.md`; the design system itself is only `docs/DESIGN.md`.
