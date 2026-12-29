# Score page: checks after Milestone 3c steps 5 and 6 (2026-12-30)

Data: invented values in a test or throwaway database.

**Checked**

- Screenshots at 390 and 1440 px, light and dark: empty, all estimates, over the mass limit (`visual/__snapshots__/test_pages/test_page/score*`), and once with every fold open.
- Phone rules (`test_phone_rules`) at 320 and 390 px: nothing scrolls sideways, targets 44 px.
- Web Interface Guidelines on the templates and styles.
- Lighthouse, mobile, snapshot mode: best practices 100, accessibility 96.
- Performance trace on the local server, no throttling: LCP 147 ms, CLS 0.

**Fixed**

- A new class `.over` also coloured the whole mass bar on Inventory red. Renamed to `.sover`.
- A new class `.seg` restyled the theme switch in the account menu. Renamed to `.fieldsw`.
- "of 110" wrapped badly beside "At least" on desktop.
- From the guidelines: `autocomplete="off"` on the estimate fields, a warning before leaving with unsaved estimates, and a wrong field is now marked and focused.

**Left open**

- Lighthouse accessibility findings in shared parts, older than this page: the accessible names of the rule light and the account button do not contain their visible text, and the message list carries `role="status"`.
- Not run yet: design critique, Impeccable audit and accessibility review. They belong to the milestone's QA (step 9).
