# The rulebook

The rules are data: one version per rulebook, and exactly one version is active. The site checks the team's data against the active one. `/rules/` lists its rules, broken ones and elimination risks first. A rule's page shows the Turkish quote, what its checks found and the data behind it; members confirm there the rules that no check can read.

## Load the 2026 rules (once, by an admin)

1. Import the model first (`import_model`): the rules refer to its requirements and capabilities.
2. See what would happen: `python manage.py import_rules data/rules/2026-v7.json --actor <admin email> --dry-run`
3. Run it again without `--dry-run`. It makes a draft: nothing is checked yet, and only admins see it.
4. In the browser: **Rules → Rulebook versions → 2026 V7 → Activate…**, write why, and confirm.

## Run every check again

Run `python manage.py check_rules`. Saving parts, log entries and dates runs the checks by itself. Use the command after restoring a backup, or after an update that changes a check. It says what changed; without an active version it has nothing to check.

## Load the 2027 rulebook (or any new version)

In the browser, when little changed:

1. **Rules → Rulebook versions → New version from 2026 V7.** Enter the year, the revision and the PDF's name. Choosing the PDF fills in its name and fingerprint (SHA-256); the file itself is not uploaded.
2. In the new draft, go through the PDF and edit, add or remove rules: quote, page, outcome, limits.
3. **Compare with 2026 V7** and read every difference.
4. **Activate…** It lists what gets weaker and which alerts close. The 2026 version is archived and stays readable. No confirmation carries over: members confirm again.

From a file, when much changed (the tests then check every quote against the PDF):

1. Put the PDF in `docs/rules/2027/` and make its text next to it: `pdftotext -enc UTF-8 -layout <file>.pdf`
2. Copy `data/rules/2026-v7.json` to `data/rules/2027-v1.json`. Change `year`, `revision`, `published_on` and `source` at its top, then the rules. A rule that is the same rule keeps its `code`.
3. `pytest rules/tests/test_rule_data.py` finds each quote on the page it cites.
4. `import_rules data/rules/2027-v1.json --actor <admin email> --dry-run`, then without `--dry-run`. Running it again updates the draft; an active or archived version is refused.
5. Compare and activate in the browser, as in steps 3 and 4 above.

## Correct a mistake

A mistake in the **active** version is corrected on the rule's own page (**Correct this rule**, with a reason).
