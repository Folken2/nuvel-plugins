# Registry: a `now` folder and day folders (0.13)

Status: accepted 2026-12-01 (option A of the registry audit).

## Problem

The audit of a live registry after five weeks found:

- 123 documents, 109 in `runs/`, 66 of them loose (written before month
  folders, or flat for an old dashboard).
- Two `2026-11` folders, plus empty `2026-11'` and `2026-12'` folders. On
  every month change the agent created the folder with a stray quote
  (copied from the `title = '2026-12'` query), then created the right one
  seconds later and left the wrong one behind.
- No document holds "the current state". Every reader, and every scheduled
  run starting with no memory, searches all of `runs/` and sorts names to
  find the newest radar. That search is the costliest step and the one the
  duplicate folders break.

## Decision

```
runs/
├── now/
│   └── 2026-12-01 1407 radar        # the current radar, and only it
├── 2026-12/
│   └── 2026-12-01/
│       ├── 2026-12-01 0730 brief
│       ├── 2026-12-01 0807 radar    # moved here when the 10:07 radar replaced it
│       └── 2026-12-01 0810 prepared T-42
└── 2026-11/ …                        # older months and loose documents stay where they are
```

1. **`runs/now/` holds the current radar.** The radar creates its new
   document in `now/`, then moves every older radar out of `now/` into that
   radar's day folder. Create first, move second: `now/` is never empty
   between the two. A move that fails is left alone: readers take the
   greatest name in `now/`, so the answer stays right.
2. **Day folders.** Every other run document goes straight into
   `runs/YYYY-MM/YYYY-MM-DD/`. Find or create the month folder, then the day
   folder in it.
3. **Exact folder names.** Folders are created with the bare name (`2026-12`,
   `2026-12-01`, `now`), never with quotes. After creating one, the agent
   checks the returned title. A wrong title means trash that folder (it just
   made it) and create it again. Among folders with the same exact name, the
   oldest is used, so duplicates converge instead of multiplying.
4. **Readers.** The current radar is the greatest `radar` name in
   `runs/now/` whose text starts with `# Radar ·`. With no `now/` or nothing
   usable in it, fall back to the search of all of `runs/` that every reader
   uses today. `now/` lives inside `runs/`, so every existing
   `'<runs id>' in ancestors` search, the dashboard's included, still finds
   everything without a change.
5. **Append-only stays true for content.** Moving a radar out of `now/` is
   the one write that isn't a create. It changes where the document sits,
   never its text. Nothing is ever edited or deleted. The only thing trashed
   is a folder the same run just created with a wrong name.

## Kept as is

- The flat `runs/` exception for dashboards older than 0.8.0.
- Older documents and folders: never moved. `config/`, `handoff/`,
  `lessons/` and `recipes/` stay flat.

## Not done, and why

- **Skipping runs where nothing changed.** The dashboard reads a missing
  scheduled radar as "the radar stopped" (`stale()`). A skipped run would
  look the same, and there's nowhere to leave a marker without editing a
  document. The day folders already contain the clutter, and readers only
  ever read the newest radar.
- **Tidying an existing registry** (the 66 loose documents, the
  wrongly named folders). It's a one-time cleanup of the user's own Drive,
  offered separately, not done by a routine.
