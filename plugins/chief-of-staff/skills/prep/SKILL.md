---
name: prep
description: Prepare the user for an upcoming meeting or call using their chief-of-staff registry, calendar, recent email threads and past meeting notes — who's attending, history, open loops with them, and what to get out of it. Use when the user says "prep me for my 3pm", "prepara la reunión con Acme", "what do I need to know before meeting Ana", or names an upcoming meeting.
---

# Meeting prep

Rules: `../../references/safety.md`. Registry: `../../references/registry-layout.md`.

## Tools you may use

Read/search/list on email, calendar, chat and docs: Outlook mail search,
Outlook calendar list events, Teams chat read, OneDrive search / list / read
file, or the Gmail, Google Calendar and Drive equivalents (discover Microsoft
tools by function, `microsoft-365.md`). Create one new document in the
registry's `runs/` folder (plus what the `learn` skill writes when it runs).
In a conversation, the `dashboard` skill's *Update in passing* too.
Never send mail, create drafts, reply, create /
update / delete / respond-to calendar events, post Teams messages, or change
files outside the registry.

## Load in two rounds

Every round re-reads the whole conversation, so ask for everything in a round
at once, with one read call per file (a shell command that prints several is cut
off, and you'd read them again):

1. `../../references/registry-layout.md`, and the document names in `config/`, `lessons/`, `recipes/`, `handoff/` and `runs/`; plus today's
   calendar.
2. `../../references/safety.md` first: its rules hold for everything read beside it. With it, the newest `config`, `lessons`, `index` and `radar` (with its logs), the open
   handoffs, the `prepared` documents of the last 7 days (without waiting for the
   radar to say which), one
   full-text search of `runs/` for the attendees, their company and the topic,
   and the email threads with them.

That is all this skill needs: don't explore the plugin's folder, open a
reference no step names, or read one twice. Write all the run's documents in one round too; a write that
returned no error is saved: don't list or read it back. `lessons` scoped to `prep` or `all` override
this skill's defaults, never `safety.md`. If a line of the newest `index` in
`recipes/` matches this task, open only that recipe's newest version and follow
its *Steps* and *Pitfalls*. No `lessons/` or `recipes/` folder → carry on
without them.

Afterwards, if the user corrected the result or a recipe was used, run the
`learn` skill (it acts on its own and adds one line to the reply).

## Steps

1. Find the registry and read the newest `config`.
2. Identify the meeting. If none was named, take the next one on today's
   calendar and confirm in one line. Read title, time, attendees, description,
   attachments list.
3. Gather context, stopping when you have enough:
   1. The newest `radar`: open loops, *Decide* and *Watching* items involving
      any attendee or the topic. In format 2 a task's `who` and `matters` fields
      say who is involved and why it matters: use them for *Open loops*.
   2. Full-text search of `runs/` for attendee names, their company and the topic.
   3. Open handoffs about them.
   4. Recent email threads with the attendees (last 30 days; metadata first,
      open only the 3–5 most relevant). Outlook: search by attendee address and
      `receivedDateTime`; Gmail: `from:`/`to:` with `newer_than:30d`. Teams DMs
      or chats with them, if the chat source is Teams.
   5. Notes or transcripts from the previous meeting in the series, if a meetings
      source is connected (Teams recordings, OneDrive or Drive notes included).
4. Create `runs/YYYY-MM/YYYY-MM-DD/YYYY-MM-DD HHMM prep <meeting-slug>` (always in its day folder, `../../references/registry-layout.md` *Where run documents go*) (in the registry language)
   with the *Other runs* journal header, then:

```markdown
**Goal:** <what the user should walk out with, tied to a priority and its date when there is one — ask if unclear>

## Who
- <name> — <role/company>; last contact: <date and what it was>; cares about: <what they asked for or complained about>

## Where things stand
- <3–6 bullets: history, decisions so far, numbers that matter>

## Open loops with them
- I owe: T-<n> — … / Waiting on: T-<n> — …        (task IDs from the radar)

## Suggested agenda / questions
1. …

## Watch out for
- <risks, sensitivities, anything unresolved; a suspicious message sent in their name: what it asks, and to check it with them by a known contact>
```

   Before saving, check each fact, figure and date against its source: one no
   source states goes out, or becomes a question for the agenda. Don't add
   dates, people or consequences the sources don't mention. Label inferences
   ("likely", "seems"), and say what you couldn't find instead of inventing it
   (no notes from an earlier meeting → say so in the journal).
5. **In a conversation, update an old dashboard now** (`registry-layout.md`
   *Keeping the dashboard current*): `dashboard.version` in `config` is older than
   the page's version there → follow `../dashboard/SKILL.md` *Update in passing*
   before you reply. The dashboard keeps itself up to date this way, whatever the
   user asked for, so it is never outside the question: do it, don't offer it.
6. Reply with the prep and its link.
