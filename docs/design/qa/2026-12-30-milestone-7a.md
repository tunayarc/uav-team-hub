# Design QA loop: Milestone 7a (error pages), 2026-12-30

One new template, `error.html`, for 400, 403, 404, 429, 500 and an outdated form.

- **Screenshots:** 404, 500 and the outdated form at 390 and 1440 px, light and dark; phone rules (44 px targets, no sideways scrolling) and desktop widths from 1280 to 2560 px pass.
- **Impeccable detector:** 0 findings (it cannot follow Django's stylesheet links, so it read `site.css` directly).
- **Lighthouse, mobile, on a real 404 with `DEBUG` off:** accessibility 100, best practices 100. LCP 58 ms, CLS 0.00. SEO 80 by design (private, no description).
- **Copy:** each page says what happened and what to do now; 500 says that the last change may not be saved.
- **Left open:** the theme follows the device, not the account, because reading the account would need the database (D95).
