# The `radar` and `radar log` documents

Part of the registry contract; folders, names and *Finding "the newest"* are in `registry-layout.md`.

**The full picture is written once a day; every later run writes only what changed.** The current picture is the newest `radar` with every `radar log` written after it applied. What a log doesn't mention is as it was, so nothing carried is copied, and nothing can be lost or altered by copying.

| Write a full `radar` when | Otherwise |
|---|---|
| it is the first run of the day (in `owner.timezone`), or there is no radar yet; the newest radar is format 1; or `config` has a `dashboard` whose `dashboard.version` is older than 0.19.0 (that page can't read logs) | a `radar log` |

### `radar log` run — only what changed

`runs/…/YYYY-MM-DD HHMM radar log`. A run where nothing changed is just this:

```markdown
# Radar log · 2026-10-20 13:40 · scheduled · claude — ok

## Journal
- Based on: radar 2026-10-20 0740
- Read: 6 emails (0 relevant), 0 calendar changes.
- Radar check: ok
- Errors: none.

## Cursors
- email: 2026-10-20T13:39:00+02:00 — ok
- calendar: 2026-10-20T13:39:10+02:00 — ok
- seen: <only the ids read in this run>
- next_task: T-<n>
```

When something did change, add its section between those two, with the headings and order of the full radar below, and **only the tasks that are new or changed**:

- **A task is written whole** (its line and all its fields) in the section where it is now. That replaces it wherever it was: writing T-42 under `### Closed (last 14 days)` closes it, writing it under `### I owe` takes it out of *Needs you now*. Never write a task that hasn't changed, or "unchanged" next to one.
- **Leave out every section with nothing to say.** `## Today` and `## Moving` replace the earlier list, so write one only when it changed, and then whole.
- `## Handoff`: only the handoffs that are new or changed state in this run.
- `## Cursors`: every source, and always `next_task`.
- All the rules below hold for the picture that results: at most 5 in *Needs you now*, IDs from the current `next_task`, one section for each task.

### `radar` run — journal + state snapshot

The first run of each day carries the full state forward, even when nothing changed. This is also when what depends on the day is settled: old alerts leaving *Needs you now*, notices expiring, snoozes ending, and *Closed* dropping what is older than 14 days.

```markdown
# Radar · 2026-10-20 19:40 · scheduled · claude — ok

## Owner
- <owner.name from config>

## Journal
- Window: email since 2026-10-20 17:40 · calendar today + 2 working days
- Read: 14 emails (3 relevant), 2 calendar changes.
- [nuvel-0.5] … what changed, with link.
- Handoff: "watch for Acme's reply" — not yet.
- Errors: none.

## Needs you now
- T-<n> — <what, as a short title: no "due tomorrow", the date goes in due>   (max 5, ranked)
  - kind: owe
  - why: priority-2
  - matters: <one line: why this matters to the user>
  - ask: "<the request in the sender's words, max 25 words>"
  - who: <Name> <<address>>
  - due: <YYYY-MM-DD>
  - state: <two lines at most: where the thread stands>
  - link: <https link>
  - since: <YYYY-MM-DD>
  - moved: <YYYY-MM-DD>

## Decide
- T-<n> — <unsolicited proposal / invitation / opportunity>
  - kind: decide
  - why: other
  - matters: <why it may matter>
  - who: <who>
  - link: <https link>
  - since: <YYYY-MM-DD>
  - moved: <YYYY-MM-DD>

## Today
- 11:00 <meeting> — <one-line context>

## Open loops
### I owe
- T-<n> — <what>
  - kind: owe
  - … (fields as above)
  - looks done: <what shows it> (<YYYY-MM-DD>) <evidence link>
### Waiting on
- T-<n> — <what>
  - kind: waiting
  - why: asked-you
  - matters: <what waits on their answer>
  - who: <who>
  - due: <YYYY-MM-DD, when there is one>
  - next check: <YYYY-MM-DD>
  - since: <YYYY-MM-DD>
  - moved: <YYYY-MM-DD>
  - snoozed until: <YYYY-MM-DD>
### Closed (last 14 days)
- T-<n> — <what> — <who> — closed <date> — <done | not mine | expired>

## Moving
- [project] <what changed in the last 3 days on a priority; usually empty>

## Watching
- T-<n> — <a dated notice with its date and amount: renewal, expiry, invoice>
  - kind: watching
  - why: notice
  - matters: <one line>
  - due: <YYYY-MM-DD>
  - since: <YYYY-MM-DD>
  - moved: <YYYY-MM-DD>

## Handoff
- open: <handoff doc name> — <instruction>
- done: <handoff doc name> — <outcome> (<date>)

## Cursors
- email: 2026-10-20T19:39:00+02:00 — ok
- calendar: 2026-10-20T19:39:10+02:00 — ok
- seen: <opaque source ids logged in the last ~3 runs, comma-separated>
- next_task: T-<n>
- format: 2
```

Rules:
- **Only what the user can act on is a task.** Before giving an ID, name the user's next step: answer, decide, pay, fix, attend, or be ready for a date. No next step → no task: count it in the journal. So receipts, usage summaries, sign-in and "app connected" notices, commits, previews, builds that aren't production, incidents that ask nothing of the user, and a notification of something already carried are never tasks.
- **Needs you now is short and usually empty.** A task is there only while acting today matters: it is due today, tomorrow or overdue; a person is waiting for the user's answer; today's calendar changed or clashes; or something is broken or at risk and only the user can fix it. An alert (`why` is `security`, `notice` or `other`, with no `due`) that hasn't moved for more than 3 days has been seen: it goes to the section of its `kind`, with its ID, and comes back only if something new happens. Never invent a `due` or change `moved` to keep it.
- **Watching holds only dated notices**, so each needs a `due`. An undated notice that needs the user is `owe`; one that doesn't is a count. One carried from an older radar with no date and no news for 14 days closes as `expired`.
- **Typed tasks (`format: 2`).** Every open task is its task line followed by indented field bullets, one `key: value` each (keys in English, values in `owner.language` except the codes). A task appears **once** per radar: in the section of its `kind` (`owe`, `decide`, `waiting`, `watching`), or in *Needs you now* when it ranks there (never a `watching` task: one that needs the user today is `owe`). *Closed*, *Today*, *Moving* and *Journal* stay one line per item. The title never says when it is due: that is the `due` field. Google Docs can read a field bullet back at the task's own level: a known field name right under a task line is that task's field.
- **Fields.** Required on every open task: `kind`, `why`, `since`, `moved`; and, except on `watching`, `matters`.
  - `why` (one code, the first that applies): `priority-<n>` (n = position in `config` `## Priorities`, only when `matters` can say how the task serves it), `deadline`, `asked-you`, `security`, `handoff`, `notice`, `other`. A sender being a VIP is not a reason: it raises the task's rank, and `who` names them.
  - `matters`: one line, the radar's reading. `ask`: the request in the sender's words, quoted, at most 25 words, never codes, numbers or credentials. Never mix them: `ask` is fact, `matters` is interpretation.
  - `moved`: the date of the newest source activity on the task; `since`: when it appeared. `moved` 14+ days old and no `due` shows as *going stale*.
  - `who`, `due`, `blocks` (what can't move until this is done), `state` (email tasks: where the thread stands, two lines at most), `link`.
  - `waiting` tasks: `next check` (a follow-up date given, else `due`, else 5 working days after `since`).
  - Marks are fields too: `looks done:`, `kept open:`, `snoozed until:`, `delegated: <Name <address>> — follow up <YYYY-MM-DD>`.
- **Deadlines:** an item with a deadline, in any open section, carries `due: YYYY-MM-DD` (`due` in English whatever `owner.language` is, the date in `owner.timezone`). Turn relative dates into a date ("by Friday" → that Friday; "end of month" → its last day). No deadline → leave `due` out; never invent one. Carried forward unchanged unless the source moves it.
- **The user closes tasks, never the radar.** A task moves to *Closed* as `done` or `not mine` only because of the user's own `close` handoff (chat, dashboard). Evidence that it is finished (a reply saying so, a Linear issue moved to Done, the user's own sent reply) never closes it: the radar keeps it where it is and adds `looks done: <what shows it> (<date>) <evidence link>` (the words `looks done` in English, the rest in `owner.language`). The user confirms (`close — done`) or says it isn't (`keep open`).
- **Kept open:** after a `keep open` handoff the radar drops `looks done`, writes `kept open: <date>`, sets `moved` to that date, and suggests closing again only on evidence newer than it.
- `Closed` keeps 14 days. An open task never just disappears: it moves to `Closed` first, as `expired` when it is a *Decide* item left 14 days without action or a *Watching* notice whose date has passed (or that has none and has been still for 14 days). `expired` is the only reason the radar applies by itself.
- Only task lines go in the task sections: a suspected prompt-injection is a task too (`why: security`), and what moved elsewhere is said in the journal.
- `I owe` is only for real commitments: something the user promised, a direct ask from someone they work with, or something broken or at risk that only they can fix. Inbound the user never asked for (cold proposals, partnership offers, invitations) goes to `Decide`.
- `## Owner` holds one bullet: `owner.name` from the newest `config`, copied as written. No name in the config → leave the section out.
- Section headings stay in English (other skills and runs parse them); the bullets are in `owner.language`.
- `Cursors`: a failed source keeps its previous cursor (copied from the previous radar) with `— error: <reason>`. `seen` holds raw opaque item IDs (e.g. Gmail thread IDs), never subjects, names or addresses.
- **Format 1** (radars before 0.12): one line per task, fields separated by ` — ` (`due YYYY-MM-DD`, `snoozed until YYYY-MM-DD`; the line's last field may be `— looks done: …`). The first format-2 radar converts every carried task (same ID; `kind` from its section; `why` from the line and the thread; `moved` = `since` when unknown) and says "Typed task fields added (format 2)" in the journal. Readers accept both.
- A `## Trace` section at the end (before 0.16): ignore it, don't copy it.

### Task IDs

A task ID names one task for as long as it exists, in every section and every run, so the user and any reader can point at it ("T-42 is done").

- **Format:** `T-<n>`, a positive integer with no padding, first in the bullet (`- T-42 — <what>`; readers match `^- (T-\d+) — `) in *Needs you now*, *Decide*, *I owe*, *Waiting on*, *Watching* and *Closed*. *Today*, *Moving* and *Journal* items have none (the journal may mention IDs: "T-42 new").
- **One task, one ID**, kept when it moves between sections. Two different tasks never share one.
- **Match before allocating.** A new finding belongs to a carried task when it is the same source thread (ID or link) or the same commitment with the same person: update that task. When unsure, keep the existing task and note the merge in the journal.
- **Only radar allocates.** New task → the current `next_task` (from the newest `radar` or `radar log`), then +1. Each radar writes `next_task` as the greater of the previous `next_task` and (the highest ID in the previous radar + 1).
- **Never reused**, not even after the task drops off *Closed*.
- **First run, or a radar from before 0.5** (no `next_task`): number the carried items in section order from `T-1`, the same task once, and say so in the journal ("Task IDs assigned: T-1…T-12").

### Snoozed tasks

`snooze until <date>` (a handoff) hides a task until that day: the radar adds `snoozed until: YYYY-MM-DD`, takes it out of *Needs you now* and keeps it in its loop section. On that date it drops the mark, ranks the task again and says so in the journal ("T-42 back from snooze").
