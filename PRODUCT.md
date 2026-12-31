# Product

<!-- impeccable:product-schema 1 -->

Durable product context for design tools (Impeccable reads this file). What to build is in `SPEC.md`; how it looks is in `docs/DESIGN.md`. This file only points to them and must not grow into a second copy of either.

## Platform

web

Server-rendered Django pages, designed for desktop (1440 px) and phone (390 px), in light and dark.

## Users

A team of 10 from the IEEE student branch at METU NCC that builds a fixed-wing UAV for the TEKNOFEST International UAV Competition, an academic advisor included if there is one. Roles: viewer (reads everything), member (ticks progress, writes log entries, edits inventory), admin (approves accounts, changes roles, edits the architecture model). They use it at their desks while designing and on their phones in the lab and at the flying field.

## Product Purpose

One private shared tool instead of Capella, spreadsheets and chat threads: the system architecture (Arcadia layers OA/SA/LA/PA) with traceability to requirements, the progress rail along the V-model with review gates, the project log, test analysis, inventory with the mass budget, the glossary, the calendar of competition dates, and the audit trail of who did what, when and why. It is where the raw material of a reproducible engineering paper lives. Success: the team uses it daily and the paper can be written from it. Full scope and priorities: `SPEC.md`.

## Operating Context

- Runs locally on one laptop first, later on an IEEE branch server (Linux VPS).
- The working prototype is `docs/prototype/index.html`; its behaviour is kept.
- Competition dates and times come from TEKNOFEST (Turkish time); the team lives in Northern Cyprus (`Asia/Famagusta`).

## Capabilities and Constraints

- Django 5.2, SQLite (PostgreSQL-compatible), plain CSS on generated tokens, small vanilla JS; no SPA, no Node build step, no CSS framework.
- Every state change is audited; nothing is hard-deleted from the UI; authorization is enforced on the server.
- Performance budget (`docs/DESIGN.md` §10): CSS + JS under 100 KB gzipped, at most two font families, no layout shift, usable before JS.

## Brand Commitments

- Quiet, technical, rounded app UI for an engineering team; minimalist, never bloated; no landing-page tropes.
- The visual system is `docs/DESIGN.md` with its tokens in `docs/design/tokens.py` (`static/css/tokens.css` is generated from it, never edited by hand). It is the only design system: do not write a second DESIGN.md, a `.impeccable/design.json` sidecar, or new tokens outside it. A new component or token goes into `docs/DESIGN.md`.
- UI copy is English, plain and sentence case. User-written data (log text, notes, names) may be Turkish.

## Evidence on Hand

- Architecture model and seed data: `data/model.json`, `data/seed_state.json`.
- Design references and screenshots: `docs/design/` (directions, the Drawing set mockup, `docs/design/hub/` screenshots).
- No testimonials, customers or metrics exist; none may be invented.

## Product Principles

1. Traceable: every change says who, what, when and why.
2. Boring, proven tools over hand-rolled ones.
3. Fast and calm: server-rendered, small, usable before JavaScript.
4. One source of truth for each thing (model, tokens, audit trail).

## Accessibility & Inclusion

WCAG 2.1 AA: contrast in light and dark, full keyboard use with visible focus, reduced motion respected, touch targets at least 44 px on phones. Turkish names and text must render and search correctly.
