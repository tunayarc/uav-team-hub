# Before a repository becomes public

A checklist for the export (`uav-team-log`) and for this code repository. Making a repository public publishes **its whole git history**: every old version of every file, every commit message and every author address. Copies made on that day cannot be called back. So look at the history, not only at today's files.

Nothing here has been done yet, and no history has been changed. Rewriting history is a decision of its own: it changes every commit's id and breaks existing clones. The simple alternative is a new repository that starts from today's files and has no old history.

## Both repositories

- [ ] The team agrees, and one person is named who does it.
- [ ] **Secrets in the whole history:** run a scanner such as `gitleaks` over all commits. Look for `.env`, `SECRET_KEY`, Google client secrets, tokens, passwords, database files, backups.
- [ ] A secret that was ever committed is **replaced**, not only removed.
- [ ] **Personal data in the whole history:** e-mail addresses, phone numbers, student numbers, home places, and names of people who did not agree. Search the commits' contents (`git log -p --all`) and messages (`git log --all --format=%B`).
- [ ] **Author e-mail in commits:** `git log --all --format="%an <%ae>%n%cn <%ce>" | sort -u`. Everyone listed agrees, or the address is a GitHub `noreply` one.
- [ ] Other branches, tags, pull requests, issues, releases and the wiki are checked too: they become public with the repository.
- [ ] **A licence** is chosen by the team (`LICENSE`). Without one, others may read but not use the work. Ask the university and the IEEE branch if they have a say.
- [ ] Read the repository once, signed out, right after the switch.

## The export (`uav-team-log`)

- [ ] It was only ever written by `export_log`: no commit made by hand (`git log --format="%an %s"`).
- [ ] Every exported text has been read, in every old version too: names, phone numbers, places, links to private files.
- [ ] Every photo in the history has been looked at: faces, screens, papers, number plates, places. Photos carry no GPS, but a picture can show where it was taken.
- [ ] Everyone who can be recognised in a photo agrees.
- [ ] Entries that were deleted or taken out of the export later are still in the history. Decide about each one.
- [ ] `data/*.csv` hold the whole inventory, with masses, and the whole progress rail, whatever was ticked on log entries. The team accepts that competitors read them, in every old version too.
- [ ] `data/*.csv`: part names, manufacturers, and the steps the team added to the progress rail contain nothing private.
- [ ] Nothing gives away what the team wants to keep from competitors before the competition.
- [ ] The licence covers texts, data and photos (for example CC BY 4.0), not only code.

## This code repository (`uav-team-hub`)

Known today (2026-12-30), to be settled first:

- [ ] **Author e-mail:** nearly all commits carry a personal address.
- [ ] **Real names in seed data and docs:** `data/seed_state.json` (`by`), `docs/prototype/index.html`, `CLAUDE.md`, `SPEC.md`, `config/settings.py`, plans, decisions, tests and design mock-ups. The snapshot images show names too; check that they are invented.
- [ ] **The seed's log entries** are the team's real first entries. Read them as if they were an export.
- [ ] **TEKNOFEST PDFs** in `docs/rules/2026/`: the rulebook, its extracted text, and the two summaries. Look for permission to redistribute; otherwise link to the official page and keep only the SHA-256.
- [ ] **Quotes from the rulebook** in `data/rules/2026-v7.json`: decide whether that many quotes may be republished.
- [ ] **Other third-party files:**
  - [ ] `.claude/skills/systems-engineering-nasa-kossiakoff/`: notes made from a copyrighted book. Remove them, or be sure they may be shared.
  - [ ] `.claude/skills/teknofest-iha-sabit-kanat-kurallari/`: made from the rulebook.
  - [ ] `.claude/skills/webapp-testing/` and `web-design-guidelines/`: keep their licences and sources (`skills-lock.json`).
  - [ ] Fonts in `static/fonts/` and `docs/design/fonts/`: OFL; the licence files stay beside them.
- [ ] **How the site is protected:** plans, reviews and QA reports list weak points. Check that each one is fixed.
- [ ] `CLAUDE.md`, `docs/plans/` and `docs/score/questions-to-finalists.md`: decide whether the team's way of working and its questions should be public.
- [ ] GitHub's secret scanning and Dependabot alerts are switched on.
