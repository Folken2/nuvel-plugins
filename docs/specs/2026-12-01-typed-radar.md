# chief-of-staff 0.12: typed radar, importance-first dashboard

Date: 2026-12-01. Status: proposed (after the 0.11 dashboard review: "with
100 to-dos it isn't user friendly; it should highlight the important ones"
and "the radar should write typed answers so the page can reuse all the
content"). Reference: the Radar-v5 skill (typed items with named fields:
`Objective:`, `Why it matters:`, `Blocks:`, `Next check:`; facts kept apart
from interpretation; one living summary per thread).

**Amended 2026-12-01, after the live review:** `effort` is dropped. A guessed
effort read as a promise ("2 min") and misled more than it helped, so the
radar no longer writes it, the checker no longer asks for it, and the page
has no effort chip, effort filter or *Quick wins* segment. Older radars that
carry the field still pass (unknown fields are ignored). The rest of this
spec stands; read every mention of `effort` below as removed.

**Amended again, same day:** `why: vip` is dropped. Who a task comes from is
not why it matters: a VIP's task gets its real reason (`asked-you`,
`deadline`, a priority) and ranks higher, and `who` already names the person.
The `## VIPs` list keeps its job in relevance and ranking. The checker
rejects `vip`; the page reads an older `vip` as `other`.

## Problem

- The radar already decides **why** a task matters (VIP, one of the
  `## Priorities`, a deadline, a direct ask), but writes it as prose inside a
  one-line bullet: `T-10 — Invitation … — Ryan Allis — visibility for "Get the
  first customers"; personal follow-up … — <link> — since 2026-11-16`.
- The page parses that line **by position** (`radar.js` `item()`: split on
  ` — `, then guess which part is `who`, `due`, `link`, `since`). The reason
  can't be read, a missing field shifts the rest, and nothing can be checked.
- So the page ranks on two signals only (`rankTodo`, `app.js:362`: overdue,
  due today, then kind), and the To-do tab groups tasks by the day they
  appeared (`vTodo`, `app.js:574`). With 100 tasks that is a timeline, not a
  list of what to do.
- Age isn't a signal. On 2026-12-01 all three *Needs you now* items were
  security alerts open 8 to 10 days: "urgent" that never moves should look
  different from something that arrived an hour ago.

## Principle

**The radar decides importance; the page displays it and lets the user
sort.** The radar has the context (`config` priorities and VIPs, the whole
thread, the user's sent mail). The page never guesses importance from a
title. Typed fields make the radar ↔ page contract checkable by
`check_radar.py`, the same way task IDs became checkable in 0.5.

## 1. The typed task block

Every open task in *Needs you now*, *Decide*, *I owe*, *Waiting on* and
*Watching* is one bullet (the task line, unchanged) followed by **indented
field bullets**, one `key: value` each:

```markdown
## Needs you now
- T-42 — Send the proposal to Acme Logistics
  - kind: owe
  - why: priority-2
  - matters: Acme is the warmest lead for the first customers.
  - ask: "Can you send the proposal by today?"
  - who: Marta Vidal <marta@acme.example>
  - due: 2026-12-01
  - effort: deep
  - state: She asked on Friday; the pricing sheet is attached; nothing sent yet.
  - link: <https://mail.google.com/mail/u/0/#all/1a2241f4bc5e6eff>
  - since: 2026-11-29
  - moved: 2026-11-29
```

- **Why nested bullets, not headings.** Tested live on 2026-12-01: Markdown →
  Google Doc → `read_file_content` keeps nested bullets as deeper-indented
  `- key: value` lines (2 spaces become 6, with one blank line after the task
  line). The task line stays `- T-<n> — <title>`, so every reader matching
  `^- (T-\d+) — ` keeps working, and there is no clash with the `### I owe`
  headings that a `### T-42` heading would cause. Parsers take "a bullet
  indented deeper than the last task line" as a field of that task.
- **Keys are English and fixed** (like section headings); values are in
  `owner.language`, except the codes below.
- **One task, one block, one place.** A task appears **once** per radar. Its
  loop is the `kind` field, not the section: a task in *Needs you now* keeps
  `kind: owe` instead of also being listed under *I owe*. (Today the same ID
  may sit in both, and readers merge by ID.) Moving a task out of *Needs you
  now* puts its block back under the section its `kind` names.

### Fields

| key | required | value |
|---|---|---|
| `kind` | yes | `owe` · `decide` · `waiting` · `watching` |
| `why` | yes | the ranking reason, one code: `priority-<n>` (n = position in `config` `## Priorities`) · `deadline` · `asked-you` · `security` · `handoff` · `notice` · `other` |
| `matters` | yes, open tasks | one line, interpretation, in `owner.language`: why this matters to the user |
| `ask` | when someone asked something | the request in the sender's words, quoted, at most 25 words; never codes, numbers, credentials (`safety.md`); the **facts** field, never mixed with `matters` |
| `who` | when a person is involved | `Name <address>` (address only when the source shows it) |
| `due` | when the source gives a deadline | `YYYY-MM-DD` (the *Deadlines* rule, unchanged) |
| `next check` | `waiting` | `YYYY-MM-DD`: when to look again (a follow-up date given, else `due`, else 5 working days after `since`) |
| `effort` | yes, open tasks | `quick` (a click or a one-line answer) · `short` (under 30 min) · `deep` |
| `blocks` | when something waits on it | one line: what can't move until this is done |
| `state` | email tasks | two lines at most: where the thread stands (what was asked, what was sent, what's open) |
| `link` | when there is one | `https` link to the source |
| `since` | yes | date the task appeared |
| `moved` | yes | date of the newest source activity on the task (new message, reply, change). The page's *going stale* signal |
| `looks done` | as today | `<what shows it> (<date>) <evidence link>`, plus the quoted sentence that shows it in `ask`-style quotes |
| `kept open` / `snoozed until` / `delegated` | as today | `YYYY-MM-DD` (delegated: `Name <address> — follow up YYYY-MM-DD`) |

*Closed*, *Today*, *Moving* and the *Journal* stay one line per item (they
are history and context, not work). *Watching* tasks need only `kind`, `why`
(`notice` or `security`), `matters`, `since`, `moved` and `due` when dated.

### Ranking rules (what the radar writes)

- `why` follows the existing order in `sources.md` *What "relevant" means*:
  VIP / handoff → priority → asks the user / has a date → reply in a waited-on
  thread → noise. The radar writes the **first** that applies.
- *Needs you now* stays max 5, ranked; its order **is** the page's *Today's
  3* (first three).
- `priority-<n>` only when the radar can say how the task serves that
  priority (in `matters`). Never stretched to fit.

## 2. Format marker and compatibility

- `## Cursors` gets `- format: 2`. `check_radar.py` enforces typed blocks
  only when the new radar says `format: 2`.
- **First typed radar** (previous has no `format: 2`): convert every carried
  task: keep the ID, title, `who`, `due`, `link`, `since`, marks; infer
  `kind` from the section, `why` and `effort` from the line and the thread;
  `moved` = `since` when unknown. Journal: "Typed task fields added (format 2)".
- **Readers accept both formats** for as long as old radars can be the
  newest (a paused install, a stale routine): `radar.js` keeps the one-line
  parser as the fallback. A one-line task becomes `why: other`, no `effort`.

## 3. `check_radar.py` (format 2)

Errors (fix and re-run, as today):

- an open task without `kind`, `why`, `since` or `moved`; an unknown `kind`,
  `why` or `effort` code; `priority-<n>` beyond the number of priorities in
  `config` (the checker gets `--config <file>` for this);
- a task ID appearing twice (the old "same ID in Needs you now and I owe" is
  now an error);
- `due`, `next check`, `since`, `moved` not `YYYY-MM-DD`; `moved` before
  `since`;
- `ask` longer than 25 words, or matching the existing secret patterns.

Warnings: an open non-watching task without `matters` or `effort`; a
`waiting` task without `next check`; `next check` in the past.

The ~150-line snapshot limit becomes ~300 lines; *Closed* and *Watching*
stay compact.

## 4. Dashboard (from the 0.12 mock)

Mock: <https://claude.ai/artifact/FEopHFPCiS11barDDBQZ21> (made-up data).

- **Parser** (`radar.js`): field blocks into `{kind, why, matters, ask, who,
  due, nextCheck, effort, blocks, state, link, since, moved, …}`; one-line
  fallback unchanged.
- **Priorities by name**: the page already reads the newest `config` live
  (for *Paused*); it also takes `## Priorities` from it, so `priority-2`
  shows as "Priority 2: Get the first customers". Not baked into the build.
- **To-do tab, *Open***:
  1. *Today's 3*: first three of *Needs you now*, numbered, `matters` as the
     subline.
  2. *Going stale* banner when tasks have `moved` 14+ days ago and no `due`:
     "N tasks haven't moved in 2 weeks", **Review**.
  3. Groups by `why`, in ranking order: Security, Priority 1…n (named),
     Deadlines, Asked you, then *Everything else* collapsed into one card
     with its count. Each group shows 3 and "Show N more". Inside a group:
     `due` first, then oldest `moved`.
  4. Each row: `effort` chip (2 min / 15 min / 1 h+), due or age signal
     ("Open 10 d", amber from 7 days).
- **Quick wins** segment: `effort: quick` tasks one after another (the
  sheet's actions, then *Done, next* / *Skip*).
- **Going stale** segment: Keep / Drop / Delegate per task, bulk apply. Drop
  writes `close — not mine`; Keep writes a new `keep open` handoff (the radar
  sets `moved` to today); Delegate opens the existing *Delegate* sheet.
- **Search** (`/`): title, `who`, `ask`.
- **Sheet**: `ask` as a quote (facts), `matters` and `blocks` (interpretation),
  `state` above the thread in *Mail*.
- *Done* and *Snoozed* segments unchanged. Grouping by day is removed.

## 5. Other readers

Surveyed 2026-12-01. Marks (`looks done`, `kept open`, `snoozed until`,
`delegated`) move from "the end of the line" to field lines. Anything that
reads a mark, a date or the closing reason **from the task line** changes.

**Writers and the contract**

- `references/registry-layout.md` 215-316 (template and rules), 318-350 (task
  IDs: "readers match `^- (T-\d+) — `" stays true), 452-458 (snoozed), 482-487
  (delegated handoff): rewritten to the field block.
- `skills/radar/SKILL.md` 117-176: write blocks; one block per task; set `why`,
  `effort`, `moved`, `next check`; the format-2 conversion.
- `references/sources.md` 91-104: the Linear example (issue key in the title,
  `looks done` as a field).
- `references/dashboard.md` 63-87: the data table and "item fields follow…"
  paragraph.

**Checkers** (`scripts/`)

- `check_task_ids.py`: one bullet per item becomes one task line plus its
  indented fields; field bullets are never items (today a bullet with `—` and
  no ID is an error, and `who: Name — …` could trip it). Link matching reads
  the `link` field.
- `check_radar.py`: `DUE_RE`, `LOOKS_DONE_RE`, `SNOOZED_RE` and the closed
  reason (`rsplit("—")[-1]`, line 198) read fields in format 2, the line in
  format 1; the new checks in §3; `LONG_BULLET` applies per field.

**Other skills** (read the radar as text; each gets a short "fields" note
instead of "the line ends with")

- `brief`: *Needs you now* order, `looks done`, `due`, `since`; may now show
  `matters` and `effort` ("3 quick ones").
- `prepare`: picks tasks with `ask` and an email `link`; uses `ask` and
  `state` instead of re-reading the thread to judge whether a reply is due.
- `prep`: matches attendees on `who`; quotes `matters`.
- `recall`: "find that `T-42` line" becomes "that `T-42` block".
- `weekly-review`: `since` → close; can count stale (`moved` 14+ days) and
  progress per `priority-<n>`.
- `learn`, `setup`: no change (they read the *Handoff* section and section
  names only).

**Tests and evals**

- `tests/test_check_radar.py`, `test_check_task_ids.py`: new format-2
  fixtures (§ Verification); existing format-1 fixtures stay and must still
  pass.
- `tests/test_dashboard.py` 148-164, 205-216: typed fixture alongside the
  one-line one; the JS and Python parsers agree on both.
- `tests/test_plugins.py` 491-505, 574-592, 604-605: literal strings from the
  contract and the radar skill, updated with the text.
- `evals/*/fixtures/registry/runs/* radar.md`: stay format 1 (they are the
  *previous* radar, which also tests the conversion).
- `evals/radar-sweep|radar-linear/graders/not-closed-on-evidence.md`
  (`'T-4 —[^\n]*looks done:'`), `urgent-issue-due.md` (`ENG-140[^\n]*due …`),
  `friday-is-a-date.md` (`due 2026-11-20`): match the block (task line, then
  `looks done:` / `due:` before the next task line).

## Out of scope

- Live Gmail "new since the radar" lane, keyboard triage, cross-device state
  (`db`), reply-and-send from the page: separate increments, listed in the
  0.11 review.
- Microsoft 365 dashboard.
- Changing the radar's schedule or sources.

## Verification

- `tests/fixtures/radar/`: `typed-ok`, `typed-missing-why` (error),
  `typed-duplicate-id` (error), `typed-ask-too-long` (error),
  `typed-priority-out-of-range` (error), `v1-to-v2-conversion` (ok with
  `--previous`), `typed-waiting-no-next-check` (warning).
- `tests/test_dashboard.py`: both parsers on the same tasks give the same IDs,
  titles, due dates and links; grouping and *Today's 3* order from a typed
  fixture; a format-1 radar still renders.
- **Live**: one interactive radar on the real registry → `check_radar.py`
  `result: ok` → the dashboard groups the real tasks; the Google Doc round
  trip of the typed blocks is read back and parsed by `radar.js` (not only
  the local Markdown).
- Evals on Haiku (as in 0.6): the radar skill writes valid format-2 blocks
  from the fixtures, 2 runs each.
