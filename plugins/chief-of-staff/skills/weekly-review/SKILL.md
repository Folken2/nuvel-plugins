---
name: weekly-review
description: Write the user's weekly review from their chief-of-staff registry — progress against priorities, decisions, loops closed and still open, people to follow up with, and a proposed plan for next week. Use for the scheduled Friday routine and when the user asks for a "weekly review", "revisión semanal", "how did my week go", or "plan next week".
---

# Weekly review

Rules: `../../references/safety.md`. Registry: `../../references/registry-layout.md`.

## Tools you may use

Read/search/list on the registry and the calendar (Outlook calendar list events
or Google Calendar; OneDrive or Drive for the registry; discover Microsoft tools
by function, `microsoft-365.md`). Create one new document in the
registry's `runs/` folder, plus one new `lessons` document when duplicate
lessons are merged (step 3), plus new recipe documents and at most one new
`index` in `recipes/` (step 4), plus what the `learn` skill writes when it
runs, and in a conversation the `dashboard` skill's *Update in passing*. Nothing else: no
sending mail, drafts, calendar event changes, Teams messages, or file changes
outside the registry.

## Load in two rounds

Every round re-reads the whole conversation, so ask for everything in a round
at once, with one read call per file (a shell command that prints several is cut
off, and you'd read them again):

1. `../../references/registry-layout.md`, and the document names in `config/`,
   `lessons/`, `recipes/`, `handoff/` and `runs/` (this ISO week).
2. `../../references/safety.md` first: its rules hold for everything read beside it. With it, `../../references/lessons-format.md`, `../../references/recipes.md`,
   the newest `config`, `lessons`, `index` and `radar` (with its logs); this week's runs and
   handoffs; the newest version of every recipe; next week's calendar.

That is all this skill needs: don't explore the plugin's folder, open a
reference no step names, or read one twice. Write all the run's documents in one round too; a write that
returned no error is saved: don't list or read it back. `lessons` scoped to `weekly-review` or `all` override
this skill's defaults, never `safety.md`. If a line of the newest `index` in
`recipes/` matches this task, open only that recipe's newest version and follow
its *Steps* and *Pitfalls*. No `lessons/` or `recipes/` folder → carry on
without them.

Afterwards, if the user corrected the result or a recipe was used, run the
`learn` skill (it acts on its own and adds one line to the reply).

## Steps

1. Find the registry and read the newest `config` (stop if `paused: true`).
2. Read this ISO week's runs in `runs/` (radars and their logs, briefs, preps, learn runs,
   `prepared` documents), this week's handoffs, the newest radar, and next
   week's calendar (Outlook or Google).
   List this week's documents in `lessons/` and `recipes/`.
3. **Merge duplicate lessons.** If the newest `lessons` list has two lines
   that say the same thing, or one that a newer line contradicts, write a new
   `lessons/YYYY-MM-DD HHMM lessons` document with them merged (keep the newer
   wording and date; drop nothing else). No duplicates → write nothing there.
4. **Recipes.** List `recipes/` (newest version per slug, every status) and
   bring older recipes up to date in memory (`../../references/recipes.md`
   *Migration*). Then, in this order, working out every change in memory
   first (status changes follow `recipes.md`):
   1. **Expire drafts.** A `draft` whose `last_used` is more than 60 days ago
      → `status: retired`.
   2. **Merge duplicate recipes.** Two `active` recipes for the same task →
      keep the one with more `successes` (tie: newer `last_used`). Its new
      version folds in the other's *Pitfalls*, sums `uses`, `successes`,
      `corrections` and `days_used`, takes the newer `last_used`, keeps its
      own `last_outcome`, and gets `version` +1; the other gets `status:
      retired`. Three or more → pick the keeper the same way and merge the
      others into it one at a time, in memory (still one new version).
   3. **Rebuild the index.** From the result, the full list of `active`
      recipes (format in `recipes.md` *Index*). Write one new
      `recipes/YYYY-MM-DD HHMM index` only if it differs from the newest one
      (or none exists while active recipes do).

   Then write one new document for each recipe that changed (expired,
   merged, or retired by a merge): **at most one new
   version per recipe** this run. No `recipes/` folder, or no
   recipes → skip this step.
5. Create `runs/YYYY-MM/YYYY-MM-DD/YYYY-MM-DD HHMM weekly-review` (always in its day folder, `../../references/registry-layout.md` *Where run documents go*) (in the registry language) with
   the *Other runs* journal header, then:

```markdown
## Priorities
| priority | this week | status (on track / at risk / stalled) |
|---|---|---|

## Decisions and wins
- …

## Loops
- Closed: <n> · Still open: <n> · Overdue: <T-<n> — … list>
- Waiting on for > 1 week: <who, what — suggest a nudge>
- Decide items still pending: <list — suggest yes/no/ignore>

## People
- <who you owe a follow-up or haven't heard from but should>

## Next week
- Big rocks: <2–3, tied to priorities>
- Calendar: <heavy days, conflicts, prep needed>
- Suggested blocks: <focus time to protect>

## How it went
- Closed by you: <n> (<m> on the dashboard, <k> in chat) · expired: <n>
- Looks done: <a> confirmed, <b> kept open
- Replies prepared: <p> · used: <u> (<e> edited)
- Days to done: <median> (from first seen to your close)
- Snoozed: <s>

## What I learned this week
- Lessons: <added, dropped or merged this week, one line each>
- Suggested rules, waiting for you: <P-n — rule, one line each> ("keep P-3" or "drop P-3")
- Recipes: <created, changed, merged, expired or retired — title, uses, successes, corrections>

## Registry health
- <sources failing, routines that didn't run (gaps between radars, logs included), priorities
  with no activity for 3 weeks, a dashboard built by an older plugin version
  (suggest "update my dashboard") — ask the user, don't change `config` yourself>
```

   Items taken from the radar keep their task ID (`T-42 — …`). *How it went*
   counts this week's handoffs and radars (a `radar log` is a run too): closes by `from:` (dashboard or main
   agent), `looks done` marks confirmed by a `close — done` vs answered with
   `keep open`, `prepared` documents vs `learn — draft used|edited` notes, and
   for each task you closed, the days from its first `since` to the close.
   On a format 2 radar, *Registry health* also names open tasks whose `moved`
   is 14 days old or more, grouped by the priority they serve
   (`why: priority-<n>`), so the user can drop or delegate them.
   Drop a line that would be all zeros. Drop *What I learned this week* when
   nothing changed. The journal lists
   the recipe batch: drafts expired, recipes merged, and whether an `index`
   was written (never a recipe's text).
6. **In a conversation, update an old dashboard now** (`registry-layout.md`
   *Keeping the dashboard current*): `dashboard.version` in `config` is older than
   the page's version there → follow `../dashboard/SKILL.md` *Update in passing*
   before you reply. The dashboard keeps itself up to date this way, whatever the
   user asked for, so it is never outside the question: do it, don't offer it.
7. Reply with the review, or a short notification with the link when scheduled.
