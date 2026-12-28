# Registry layout

The registry is a folder in the user's own storage (Google Drive, OneDrive, SharePoint, or a local/synced folder): the chief of staff's only memory **and** its logbook. Routines run in brand-new sessions that know only what it says, and the user's conversation never saw them run: routines → main agent through `runs/`, main agent → routines through `handoff/`. Every document must make sense to a reader with zero prior context.

Each kind of document has its contract in one file; open it only to write that kind, or when a skill names it:

| Document | Contract |
|---|---|
| `config` | `config-format.md` |
| `radar`, `radar log`, task IDs, typed fields, snoozed tasks | `radar-format.md` |
| `handoff` | `handoff-format.md` |
| `lessons`, proposed lessons | `lessons-format.md` |
| `prepared T-<n>` | `prepared-format.md` |
| `recipe <slug>`, `index` | `recipes.md` |
| `brief`, `prep`, `weekly-review`, `recall`, `setup`, `learn` | *Other runs*, below |

## The one rule: every run writes one new document; the newest wins

Storage connectors can often create files but not edit them, so the registry is **append-only**: nothing is edited in place, each skill run creates one new document, and "the current X" is the newest document of that kind. One kind has a companion: after the day's full `radar`, each run writes a short `radar log` with only what changed (*The current radar*, below).

**Write each document once, with its full final content**, checked first if it has a check. Never create a placeholder, stub, test or "reserve the name" document: it can't be replaced, and readers take the newest as the current state. The first line must match the name (`recipe` → `# Recipe ·`, `lessons` → `# Lessons`, `learn` → `# Learn ·`). If wrong content was saved anyway, create the right document at once with the next minute in its name: the newest wins, so nobody has to delete anything. Wrong content means a wrong task, section or field, never spacing or how the storage shows a list, and it is corrected once: a run leaves one document of each kind, two at the very most.

```
Chief of Staff/
├── README                                # for humans, written once by setup
├── config/   2026-10-20 1935 config      # newest = configuration in force
├── runs/     2026-11/2026-11-02/2026-11-02 0807 radar     # month folder, day folder
│                                         2026-11-02 1007 radar log # what changed since; one per later run
├── handoff/  2026-10-20 1945 handoff     # one instruction from the main agent / user
├── lessons/  2026-10-28 1012 lessons     # full list; newest wins
└── recipes/  2026-11-02 0915 recipe propuesta-cliente     # newest wins per slug
              2026-11-02 0916 index       # active recipes; newest wins
```

Folder names are fixed and in English.

### Document names

`YYYY-MM-DD HHMM <kind>[ <slug>]`, in the owner's timezone, 24 h. Names sort chronologically, so the newest is the greatest name. `<kind>` is one of `config`, `radar`, `radar log`, `brief`, `prep`, `weekly-review`, `recall`, `setup`, `learn`, `prepared` (always followed by its task ID: `prepared T-42`), `handoff`, `lessons`, `recipe` (always followed by its slug), `index`.

The registry never overwrites. If a document with the intended name already exists (two writes in the same minute), use the next minute instead; never replace or write a second file with the same name.

**A create call that failed may have saved the document anyway** (a timeout, or an error after the file was made). Before trying again, list the day folder for that name. It is there → it is saved: go on. It isn't → create it once more, with the same name. An answer that carries the new file's id is a save, whatever size it shows. Never save the same text under a second name: that leaves copies nobody can remove.

### Where run documents go

"Create `runs/<name>`" means in its day folder, `runs/<YYYY-MM>/<YYYY-MM-DD>/<name>`, both dates taken from the document's own name. A `radar` and a `radar log` too.

**Unless** the newest `config` has a `dashboard` whose `dashboard.version` is older than 0.8.0: that page only reads documents directly in `runs/`, so `radar`, `brief` and `prepared` documents go flat in `runs/` until the `dashboard` skill records a newer version. No `dashboard` line → day folders.

#### Find or create a folder

A local or synced folder: write to the path. With a connector, for the month folder in `runs/` and then the day folder in it:

1. **Look** among the direct children of the parent for a folder whose title is exactly the name (Drive: `parentId = '<parent id>' and title contains '<name>' and mimeType = 'application/vnd.google-apps.folder'`, then keep only exact title matches; OneDrive: list the parent's children). Several exact matches → use the oldest (`createdTime`, else the first listed).
2. **None → create it** with the bare name as the title, `2026-11` or `2026-11-02`: never quotes, never the query text (Drive: `create_file` with `title: 2026-11`, `contentMimeType: application/vnd.google-apps.folder`, `parentId: <parent id>`).
3. **Check the returned title.** Not exactly the name → trash that folder (this run just created it; it is the one thing a run may trash) and create it again, once. Still wrong → write the document in the parent folder and note it in the journal.

**Never move, rename or edit a document**, a radar included: scheduled runs can't do it without an approval nobody is there to give. `config/`, `handoff/`, `lessons/` and `recipes/` are flat.

### Formats by storage

Google Drive connector → a **Google Doc** (upload Markdown with conversion on; why in `storage.md`). OneDrive / SharePoint → `.md`, or `.docx` when `config` says so. Synced or local folder → `.md`. **No document uses frontmatter**: structured data is `- key: value` bullets.

## Finding the registry

Every skill locates it the same way, stopping at the first hit:

1. **The prompt.** Routines created by `setup` always end with `Registry: <storage.kind> <folder id or path>` — use it.
2. **Search the storage** for a folder titled `Chief of Staff` (Drive: `title = 'Chief of Staff' and mimeType = 'application/vnd.google-apps.folder'`; OneDrive: list the children of the drive root and match the folder name `Chief of Staff`) that contains a `config` folder. On a computer, `~/.chief-of-staff.json` (`{"kind": "...", "root": "..."}`) may also point to it.
3. **Ask the user** — only in an interactive session. In an unattended run, stop and report that the registry could not be found; never create one.

The subfolder IDs are in the newest `config` under `storage.folders`.

**Tested on a real tenant (2026-11)**: on Microsoft 365 use what the connector offers by function ("list folder children" is the most dependable); no Drive query syntax applies.

## Finding "the newest"

**Every reader, the radar included:** take the greatest name that contains the kind, sorting names yourself; never trust the order returned, modified time or a search ranking.

- **Drive:** `'<runs id>' in ancestors and title contains 'radar' and createdTime > '<now − 3 days, RFC 3339>'`. For `runs/` always `in ancestors`, never `parentId` (it has month and day folders); the other folders are flat, so `parentId` is fine there. Nothing back, or only `radar log`s without the full `radar` they follow → widen to 14 days, then no limit.
- **OneDrive, SharePoint, local folder:** list the children. For `runs/`, the newest day folder of the newest month, then the day before, and so on, stopping at the first that has the kind. Page until the list is exhausted.

### The current radar

**Wherever a skill says "the newest `radar`", it means the full radar plus its logs:** the greatest name that ends in `radar`, and every `radar log` with a greater name (the same search returns both). Read them all in the same round, then go through the logs from oldest to newest:

- a task in a log replaces that task, whole, wherever it was, and is now in the log's section;
- `## Today` or `## Moving` in a log replaces the earlier one; `## Handoff` and `## Cursors` lines replace the line of the same handoff or source;
- everything a log doesn't mention is unchanged. "As of" is the time of the last log.

Each task's latest version is the answer: never quote the morning's when a log changed it.

### Older registries and stubs

- **Older registries** keep documents directly in month folders (before 0.13) or in `runs/` (before 0.8), and 0.13 kept radars in `runs/now/`: look there when the day folders have none, and for a `radar` compare with `runs/now/` if it exists.

**Skip a radar that isn't one.** If its text doesn't start with the `# Radar ·` header (`# Radar log ·` for a log), it is a stub (e.g. only `PLACEHOLDER`): take the next greatest name.

### Keeping the dashboard current

Only in a conversation with the user, never in a scheduled run. The dashboard page was last changed in version **0.19.0**. If the newest `config` has a `dashboard` whose `dashboard.version` is older than that (compare the numbers: 0.9.2 is older than 0.19.0) and no `dashboard.skip` naming that version, update it, without offering or asking first: finish this run's own work, then follow *Update in passing* in the `dashboard` skill (`skills/dashboard/SKILL.md`), before the final reply. That section says when the user is asked. No tool here that publishes artifacts, or no way to run code → skip it and say nothing.

## Other runs (`brief`, `prep`, `weekly-review`, `recall`, `setup`, `learn`)

```markdown
# Brief · 2026-10-21 07:30 · scheduled · claude — ok

## Journal
- Based on: radar 2026-10-21 0600. Read: calendar today.
- Notes: <anything missing or odd>

<the brief / prep / review itself>
```

Headings and keys stay in English (skills parse them); the text is in `owner.language`.

The header is always `# <Kind> · <date> <HH:MM> · scheduled|interactive · <who runs it> — ok|partial|error`. Any item they copy from the radar keeps its `T-<n>`, so the user can reply with it.

## Searching history

"What happened with X": search the full text of all of `runs/`, old layouts included (Drive: `'<runs id>' in ancestors and fullText contains 'Acme'`; OneDrive / local: a recursive search under `runs/`), and quote the matching run's name as the "when".

## Writing rules

- Write in `owner.language`. Dates `YYYY-MM-DD`, times in `owner.timezone`.
- Link to the source instead of copying it. Quote at most one line of any email.
- Never write secrets, one-time codes, passwords, bank or ID numbers, or health details, even when they appear in a source. See `safety.md`.
