# Design QA loop: Milestone 3c (Score), 2026-12-30

Pages: Score, Compare, a scenario, New scenario, The field; and the shared top bar and message list. Data: invented values in a throwaway database. This file replaces `score.md`, the notes after steps 5 and 6.

## How each step ran

| Step | Tool | Ran as |
|---|---|---|
| Screenshots | `pytest visual` | 390 and 1440 px, light and dark. The changed baselines were looked at, most as contact sheets. |
| Critique, audit, polish | design-critique, `/impeccable audit` and its detector | On the screenshots, templates and CSS. Detector: 0 findings. No P0 or P1; the P2s below are fixed. |
| DevTools | Chrome DevTools MCP | Lighthouse in snapshot mode with every fold open; traces on the local server without throttling. |
| Guidelines, accessibility | web-design-guidelines, accessibility-review | On the score templates and CSS; reflow, labels, headings and target size measured at 320 px with every fold open; the field page by keyboard only. |

## Numbers

| Page | Accessibility | Best practices | LCP | CLS |
|---|---|---|---|---|
| Score, with a message shown | 100 (was 96) | 100 | 207 ms | 0.00 |
| Compare, four columns | 100 | 100 | 210 ms | 0.00 |
| Scenario | 100 | 100 | 175 ms | 0.00 |
| New scenario | 100 | 100 | 88 ms (observer, warm cache) | 0.00 |
| The field, every item open | 100 | 100 | 223 ms | 0.00 |

- SEO is 80 by design (private, no description).
- **CSS and JS, gzipped** (budget 100 KB): tokens 1.5, `site.css` 16.9, `site.js` 3.0 KB. No score page has a script of its own.
- At 320 px: no sideways scrolling, one `h1`, no skipped heading, no field without a label, no target under 44 px.

## Fixed

- **Shared, accessibility:** the names of the rule light and the account button now contain their visible text; the message list is a list again, inside the live region.
- **P2:** a scenario's page showed only the two tasks, so its parts did not add up to its total. It now shows the video, the 0.7 factor, a pole penalty and the conduct penalty.
- **P2:** Compare showed "–" both for "not flown" and "no total". It now says "Not flown" and "Task points only".
- **P2:** "No payload part is on the aircraft. by …" read as one broken sentence.
- **P3:** tables, headings and lists of one page had slightly different widths; uneven gaps on Compare and in the scenario form; no way to New scenario from Compare once one was saved.

## SPEC §10c and §10e against what is built

Missing before this step, now built:
- **§10c, "the selected rulebook version":** the page always used the active one. Once two versions have a formula, it offers them (D88).
- **§3, links from Activity:** changes of base values and estimates did not link to their target.

Missing: only the **generator** of random fields (Should, postponed, D79).

Built, but different from the first wording, by decision: the parts' sum is a floor and not the empty mass (D85); no preset is calibrated, because no published values were found (D79).

## Left open

- **P3:** the open points S1 to S11 and the words "V7 leaves this open" and "V7 asks for equal payloads" are written for the 2026 rulebook. Check them when the 2027 one arrives.
- **P3:** with four columns, Compare is long on a phone, as each item lists its columns under each other.
- **P3:** with every value missing, the phone page lists them twice: as values and as form fields.
- **Not taken, because DESIGN.md decides:** Title Case headings and dates formatted in the browser.
- Not tested with a real screen reader or on a real phone.
