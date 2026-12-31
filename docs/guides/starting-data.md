# Starting data: model, progress, log, parts and calendar

The commands run in the project folder with the virtual environment active ([README](../../README.md#run-it-on-your-computer)).

## The model

`import_model` loads the four layers, their elements, flows, requirements and glossary from `data/model.json`. Run it again whenever the file changes: it updates what changed, retires what left the file (nothing is deleted), keeps owners and ticks, and writes one audit event. With an unchanged file it prints "No changes." and writes nothing. `--actor you@metu.edu.tr` records an admin as the one who ran it; without it the event says "system".

## The starting progress, log and parts

`import_seed` ticks the steps that `data/seed_state.json` marks as done, once. It never unticks, so it is safe to run again ("Ticked 0").

`import_seed` also adds the seed's log entries (`l1`, `l2`, …) to the Project log. It only creates: an entry already there (edited or not) is never changed, so a second run prints "Log: added 0 entries; already there 7". The whole file is checked first; one bad entry writes nothing.

It also adds the seed's parts (`i1`, `i2`, …) and their units to the inventory, create-only in the same way: a part that is there already (edited, deleted, or added by hand under the same name) is left alone with its units. A wrong category, status, physical node or link writes nothing, from any part of the file.

## The calendar

`migrate` fills the calendar with the competition's stages, estimated from the 2026 dates. Admins add team milestones and mark dates Official on the **Calendar** page; the countdowns and the phase bar follow. One team milestone can carry the mark "Technical inspection": the rule checks compare the aircraft with that day.
