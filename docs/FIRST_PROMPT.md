# First prompt for Claude Code

Paste the text below into Claude Code (run `claude` inside the repo folder).

---

Read `CLAUDE.md` and `SPEC.md` fully, then open `docs/prototype/index.html` and skim `data/model.json` and `data/seed_state.json` so you understand what the prototype does and what data we start with.

Then:

1. Summarise back to me in Turkish, in at most 10 bullet points, what you are going to build and in which order. List anything in the spec you find ambiguous or contradictory, with your proposed answer for each.
2. Wait for my "go".
3. After my go, do **Milestone 1 (Skeleton)** and **Milestone 2 (Users and audit)** only. Create the custom user model before the first migration. Use Plan mode for Milestone 2's data model and show it to me before writing code.
4. After each milestone: run ruff, pytest and `manage.py check`, start the server, tell me the URL and exactly what to click to see the result, then commit. Do not push.

Do not start Milestone 3 until I have looked at the result in my browser.
