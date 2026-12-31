# The export for the paper

`export_log` writes a readable copy of the project into its **own** git repository (`uav-team-log`): one Markdown file per log entry, its photos, and CSV tables of test results, inventory, components and progress. The site stays the source: nothing is ever read back.

**That repository is meant to become public one day, with its whole history.** So:

- An entry is exported only if its author, or an admin, ticked **Include in the export** on its form. It is off by default. The command says how many entries it left out.
- **Inventory, components and progress are always exported**, whatever is ticked: every part's name, manufacturer, unit counts and mass, and every step of the progress rail. Once the repository is public, **competitors can read them**, old versions too.
- No people's names, e-mails, notes, serial numbers or datasheets are exported. Names in a text and faces in a photo cannot be found by a program: check them before you tick the box.
- What was exported once stays in that repository's history, even if the entry is deleted here.
- Before it is made public, work through [`GOING_PUBLIC.md`](../GOING_PUBLIC.md).

## Once, when the team starts using the site

1. On GitHub, make a new **private** repository `uav-team-log`. Add nothing to it: no README, no `.gitignore`, no licence. (A file made there is a commit under your own name and address.)
2. Clone it beside this folder, not inside it, and let the command mark it:

```bash
git clone https://github.com/<owner>/uav-team-log.git ../uav-team-log
python manage.py export_log ../uav-team-log --init     # marks the clone and writes the first files
```

3. Go on with [Every time](#every-time). From then on only `export_log` writes to it: a commit made by hand would publish its author's address.

## Every time

```bash
python manage.py export_log ../uav-team-log                    # writes files, commits nothing
git -C ../uav-team-log add --intent-to-add .                   # so that the next line shows new files too
git -C ../uav-team-log diff                                    # read what would be published; open new photos in images/
python manage.py export_log ../uav-team-log --commit           # commits, under a neutral name
python manage.py export_log ../uav-team-log --commit --push    # and pushes; never by force
```

With unchanged data it changes nothing. It refuses this repository, any folder that is not its own clone, and a file somebody changed by hand. `--actor <admin email>` names you on the Activity page.

The CSV files use commas and UTF-8. If Excel puts a whole row into one column (Turkish settings), use **Data → From Text/CSV** instead of a double-click.
