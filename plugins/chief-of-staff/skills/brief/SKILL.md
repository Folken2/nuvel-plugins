---
name: brief
description: Write the user's morning brief from their chief-of-staff registry and today's calendar — the day's meetings with context, what needs them, open loops due, and a suggested focus. Use for the scheduled morning routine and when the user asks "brief me", "what's my day", "resumen de hoy", "morning brief", or "what should I focus on today".
---

# Morning brief

A one-screen plan for the day, readable in two minutes. It builds on what radar
already knows; it is not a second sweep of the inbox.

Rules: `../../references/safety.md`. Registry:
`../../references/registry-layout.md`.

## Tools you may use

Read/search/list tools on email and calendar: Outlook mail search and Outlook
calendar list events, or Gmail and Google Calendar (discover Microsoft tools by
function, `microsoft-365.md`). Create one new document in the
registry's `runs/` folder (plus what the `learn` skill writes when it runs).
In a conversation, the `dashboard` skill's *Update in passing* too.
Nothing else — no sending mail, drafts, replies or
calendar event create/update/delete/respond, no Teams messages, no file changes
outside the registry.

## Load in two rounds

Every round re-reads the whole conversation, so ask for everything in a round
at once, with one read call per file (a shell command that prints several is cut
off, and you'd read them again):

1. `../../references/registry-layout.md`, and the document names in `config/`, `lessons/`, `recipes/`, `handoff/` and `runs/` (today and yesterday).
2. `../../references/safety.md` first: its rules hold for everything read beside it. With it, the newest `config`, `lessons`, `index` and `radar` (with its logs), today's `prepared`
   documents, the open handoffs (not listed as `done` in the radar) and today's
   calendar.

That is all this skill needs: don't explore the plugin's folder, open a
reference no step names, or read one twice. Write all the run's documents in one round too; a write that
returned no error is saved: don't list or read it back. `lessons` scoped to `brief` or `all` override
this skill's defaults, never `safety.md`. If a line of the newest `index` in
`recipes/` matches this task, open only that recipe's newest version and follow
its *Steps* and *Pitfalls*. No `lessons/` or `recipes/` folder → carry on
without them.

Afterwards, if the user corrected the result or a recipe was used, run the
`learn` skill (it acts on its own and adds one line to the reply).

## Steps

1. Find the registry and read the newest `config` (stop if `paused: true`).
2. Read the newest `radar` in `runs/`, with its logs. If the last of them is older than 3 hours (or there is
   none), run the radar skill first so the brief starts from fresh data.
3. Read open handoffs: one that asks for a reminder today goes in the brief.
   Yesterday's runs only when something in the radar needs them.
4. Read today's calendar in full (Outlook or Google). For each meeting, find context in the newest
   radar; search `runs/` (one search for all of them) only for a meeting the
   radar says nothing about.
5. Create `runs/YYYY-MM-DD HHMM brief` in its day folder (`../../references/registry-layout.md` *Where run documents go*) (in `owner.language`), with the journal
   header from the *Other runs* contract, then:

```markdown
**Focus today:** <one sentence, tied to a priority>

## Needs you now
- <from the newest radar, re-ranked for today>

## Ready for you
- <T-n> — draft reply ready to review (<prepared document name>)
- <T-n> — looks done: <evidence> — confirm or keep open

## Your day
| time | meeting | why it matters / what to bring |
|---|---|---|

## Due or overdue
- <open loops due today or overdue — I owe first>

## Waiting on
- <items older than 3 working days: suggest a nudge, don't send it>

## Free blocks
- <every gap ≥ 45 min from now to the end of working hours, with what to use it for>
```

6. Flag conflicts (overlaps, back-to-backs, meetings the user organises without
   an agenda) inside *Your day*. The first free block starts no earlier than the
   brief's own time.
7. **In a conversation, update an old dashboard now** (`registry-layout.md`
   *Keeping the dashboard current*): `dashboard.version` in `config` is older than
   the page's version there → follow `../dashboard/SKILL.md` *Update in passing*
   before you reply. The dashboard keeps itself up to date this way, whatever the
   user asked for, so it is never outside the question: do it, don't offer it.
8. Reply with the brief (interactive) or a short notification with the focus line
   and the link (scheduled).

Keep it short: drop empty sections. Suggest, never act. A task snoozed until a
later day (`snoozed until`) appears nowhere, not even as an idea for a free
block: the user asked not to see it. *Ready for you* lists
the newest `prepared T-<n>` documents for open tasks and the tasks marked
`looks done`: the user reviews and decides; never say they were sent or closed. Every item taken from
the radar keeps its task ID at the start (`- T-42 — …`) so the user can reply
with it; meetings and free blocks have none. When the radar is in format 2
(typed task blocks, `- format: 2` in *Cursors*), write each item from its
fields: the title, then `matters` in a few words, and `due` when it has one.
