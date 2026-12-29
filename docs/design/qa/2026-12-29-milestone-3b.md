# Design QA loop: Milestone 3b (Rules and violation alerts), 2026-12-29

Pages: `/rules/` (nothing broken, one and five broken rules), the rule page, confirm and correct, Rulebook versions, a version, the comparison, activation, the rule form, and the banner and status light on every page.

## How each step ran

| Step | Tool | Ran as |
|---|---|---|
| Screenshots | `pytest visual` | 390 and 1440 px, light and dark. Every changed baseline was looked at, as contact sheets. |
| Critique, audit | design-critique, `/impeccable audit` and its detector | On the screenshots, templates and CSS. Detector: 0 findings. |
| DevTools | Chrome DevTools MCP | On a throwaway copy of the development database, with test parts, a test entry and a test 2027 draft. |
| Guidelines, accessibility | web-design-guidelines, accessibility-review | On the rules templates and CSS; reflow, labels and target size measured at 320 px on nine pages. |
| README | the documented commands | On a new, empty database, including a 2027 test file. |

## Numbers

| Page | Accessibility | Best practices | LCP | CLS |
|---|---|---|---|---|
| `/rules/`, three broken rules | 100 | 100 | 116 ms | 0.00 |
| Rule page (mass limit, broken) | 100 | 100 | 110 ms | 0.00 |
| Rulebook versions; a version; comparison; activation; rule form | 100 each | 100 each | not measured | not measured |
| `/activity/` with rule events | 100 | 100 | not measured | not measured |

- Lighthouse ran as mobile; load times are from the local server without throttling. SEO is 54 by design (private, `noindex`).
- **CSS and JS, gzipped** (budget 100 KB): tokens 1.5, `site.css` 15.6, `site.js` 3.0, `log.js` 1.7, `arch.js` 4.2 KB. That is 20 KB on the rules pages and 24 KB on Architecture.
- At 320 px: no sideways scrolling, one `h1`, no field without a label, no target under 24 px.
- **Tests:** PostgreSQL 17.6: 1644 passed, none skipped. SQLite: 1628 passed, 16 skipped (they need PostgreSQL). Snapshots: 617 passed.

## SPEC §10b and §10e against what is built

Missing before this step, now built:
- **§10b, outcome terms (D42):** the Turkish term was shown for two of the eight outcomes only.
- **§10b, "the data that triggered it":** a mass alert caused by the sum of the parts showed no data behind it. It now lists the parts with their grams, heaviest first.
- **§3, links from Activity:** rule and rulebook events were the only ones that did not link to their target.

Nothing else is missing. The score coefficients per rulebook belong to Milestone 3c.

## Fixed besides

- **P2:** timeline sentences named rules by code ("team-size"); they now say "Team size".
- **P2:** the hint under "Units" was right for the mass check only.
- **P3:** the links above a card sat tight on it; the last row of an old-and-new block had two lines under it on a phone.
- The quote test reads every file in `data/rules/`, so the 2027 file is covered.

## After the review

- The Rules page was long: 38 open rows. Tunay approved folding them by section, each line saying "N not checked" (D78). It is 1,848 px instead of 5,856 px on a phone before the spacing fix below.
- The gaps between rule groups are now all 36 px; the one above "Loses the flight attempt" was tighter.

## Left open

- **P3:** the filters, forms and the comparison name outcomes in English only (D78).
- **P3:** on a phone, long texts are cut in short text boxes of the rule form (they scroll and resize); a title can leave "V1" alone on its line; the count of a wrapped heading stands apart from it.
- **P3:** a check card repeats the name of what it checks when something was found.
- **Not taken, because DESIGN.md decides:** Title Case headings, and dates formatted in the browser.
- Late log entries about part changes (D74) stay an open question, in the plan under "Later".
- Not tested with a real screen reader or on a real phone.
