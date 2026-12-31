# Tests

The five checks before every commit are in the [README](../../README.md#work-on-the-code). This page is about the two kinds of tests that need more than `pytest`.

## The tests on PostgreSQL

A server runs PostgreSQL with two database users: one owns the tables, the other runs the site and can only read and add audit events. `tools/postgres_tests.py` runs the same tests that way, on a PostgreSQL of its own that it starts in a temporary folder and removes again. Nothing is installed and `var/db.sqlite3` is not touched.

```bash
# --bin: the folder with initdb. On Windows, unpack the official zip version anywhere outside this repository.
python tools/postgres_tests.py --bin <...>/pgsql/bin
python tools/postgres_tests.py --bin <...>/pgsql/bin rules/tests   # a part of them
python tools/postgres_tests.py --bin <...>/pgsql/bin --keep        # only the server; Ctrl+C ends it
```

Run it after a new migration, a new app (its tables need a line in `core/privileges.py`) or raw SQL.

## Visual snapshot tests

`visual/` renders every page at 390 and 1440 px, in light and dark, with Chromium (Playwright) and compares it with the baseline images in `visual/__snapshots__/`. The clock is frozen (Saturday 5 December 2026, 20:33 in Cyprus), so the pages look the same on any day. Baselines are per platform (the file name ends in `win32`, `linux`, …), because fonts render differently.

```bash
python -m playwright install chromium     # once, about 150 MB, outside the project
pytest visual                             # a failure leaves actual/expected/diff images in visual/snapshot_failures/
pytest visual --update-snapshots          # only for an intended change: look at every image, then commit them
```

The plain `pytest` run does not include them (they run in their own session; see `visual/conftest.py`).
