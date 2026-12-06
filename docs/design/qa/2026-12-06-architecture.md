# Design QA loop: Architecture and Glossary (Milestone 3), 2026-12-06

This run covers the pages that Milestone 3 added: Architecture (all four layers, a selected element, the owner filter, the progress rail) and the Glossary. The data is the real model, imported from `data/model.json` and `data/seed_state.json`, with owners and one tick by a member set by the visual scene.

## How each step ran

| Step | Tool | Ran as |
|---|---|---|
| 1. Screenshots | webapp-testing (Playwright) | `pytest visual`: six new pages (`architecture`, `-sa`, `-la-node`, `-pa`, `-me`, `glossary`) at 390 and 1440 px, light and dark. Each baseline was looked at, the long phone pages in crops. |
| 2. Critique, audit, polish | `/design:design-critique`, `/impeccable audit`, `/impeccable polish` | The critique ran on the baselines; the audit scored 18/20. Polish ran on the page after the fixes. `impeccable detect --json --changed`: 0 findings. |
| 3. DevTools | Chrome DevTools MCP (Microsoft Edge), signed in as an admin on a scratch copy of the database | Lighthouse mobile on `/?layer=la&node=det`, `/?layer=pa` and `/glossary/`; a cold performance trace of `/?layer=pa` on a 390 px phone; transfer sizes measured in the page. |
| 4. Guidelines, a11y | web-design-guidelines, `/design:accessibility-review` | On the new templates, `arch.js` and the Architecture part of `site.css`, plus measurements in the browser (contrast, tab order, the tick's ring). |
| 5. Baselines | `pytest visual` | 140 passed (snapshots and the phone rules at 320 and 390 px). |

## Findings and fixes

| Step | Priority | Finding | Fix |
|---|---|---|---|
| 2 critique | P1 | At 1440 px the V-model and the diagram were scaled down to fit beside the rail, so node labels were about 9 px, under the 13 px floor. | The V-model, tabs, filter and diagram span the page; the rail stands beside the details, elements and extras below them. |
| 2 critique | P1 | On a phone the 44 px tick was a heavy filled square. | It draws its 26 px box inside the 44 px target (a transparent border); a ticked box keeps its fill inside the same 26 px. |
| 2 critique | P2 | Forty "Show" links on the rail said nothing on their own. | Each linked step names its element with a chip: layer tag and label. |
| 2 critique | P2 | The two "books" disclosures had no chevron. | Added, like every other disclosure. |
| 2 critique | P3 | The "Progress" jump link showed only below 1181 px. | Shown at every width: on desktop the rail starts below the diagram. |
| 2 audit | P1 | Faded boxes and rows (owner filter, selection) were at 32 to 45 % opacity, under 4.5:1. | The diagram fades to 65 % (labels measured at 5.08:1 light, 5.27:1 dark); a faded list row is muted text on an outline (6.23:1, 7.30:1). The class is `.faded`, because `.dim` is the dimension line. |
| 2 audit | P2 | "Checked against the books" had its heading inside a `summary`. | The heading and its note stand above the disclosure. |
| 2 audit | P3 | The requirement, TPM and ICD tables had no name. | Each table is named by its heading (`aria-labelledby`). |
| 2 polish | P2 | The tick had no pending state: the button is disabled while its request runs, and nothing showed it. | A pending tick shows its check faintly and a progress cursor. |
| 4 guidelines | P3 | Diagram boxes had no hover state. | A heavier edge on hover; focus and selection keep the brand outline. |

## Measurements

| Check | Result |
|---|---|
| Lighthouse mobile, accessibility | 100 on all three pages |
| Lighthouse mobile, best practices | 100 on all three pages |
| Lighthouse SEO | 54: no description and `noindex`. Intended: the hub is private (D40). |
| LCP, `/?layer=pa`, phone, cold, local | 226 ms (TTFB 39 ms, render delay 187 ms) |
| CLS | 0.00 |
| Console | no errors or warnings |
| CSS + JS, gzipped | 19.5 KB: site.css 11.8, tokens.css 1.5, arch.js 4.0, site.js 2.2 (budget 100 KB) |
| HTML, `/?layer=pa`, gzipped | 14.6 KB (133 KB raw: the ICD table with an owner form per row) |
| Fonts | 91 KB, three woff2 files (budget 160 KB) |
| Tick ring (non-text contrast) | `--edge` on the rail: 3.5:1 light, 3.3:1 dark |
| Tab stops, LA layer, desktop | 220: diagram 29, element list 29, rail 121, the rest 41 |

## Accessibility review (WCAG 2.1 AA)

No critical or major issue is open. Every control has a name, the filter and forms have labels, focus is visible, the diagram on a phone is hidden from assistive technology (the list does its job, D52), and each diagram box is a link whose name includes its progress, owner and filter state.

| # | Issue | Criterion | Severity | Status |
|---|---|---|---|---|
| 1 | A failed form (an empty reason, an unknown person) shows its message at the top of the page, while the redirect lands on `#details` or the step, out of view. | 3.3.1 | Minor | Open (see below) |
| 2 | On desktop a keyboard user passes 29 diagram links and then the same 29 in the element list before reaching the details. | 2.4.1 | Minor | Open: the page's skip link and the "Progress" jump link bypass both; the duplication is what makes the page work without script. |

## Left open, and why

- **Error messages far from their form** (finding 1). The fields are `required` and the people are a closed list, so the browser stops nearly every bad submit before it reaches the server. Moving the message next to the form needs the page to carry form errors through the redirect. Decided: the first item of Milestone 4, before the log forms (SPEC §12).
- **The layout change** (critique P1). Decided: both. From 1800 px the rail is a full-height column beside everything; between 1181 and 1799 px the diagram spans the page and the rail sits beside the content (commit 9e82f10, snapshot at 1920 px). The V-model arrows no longer cross the PA and component-verification boxes.
