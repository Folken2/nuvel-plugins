# Dashboard

A private web page (a claude.ai artifact) where the user works through the
chief of staff's to-dos without opening a chat: what needs them, decisions,
what they owe, what others owe them, today's calendar, and things worth
knowing. It reads the registry **live**, through the viewer's own connectors,
every time it opens. Created by the `dashboard` skill (setup runs it).

## Always built the same way

The page is never written by hand, by Claude or anyone else. It is always:

1. the template in `templates/dashboard/` (`index.html`, `app.css`,
   `strings.js`, `radar.js`, `app.js`), shipped with the plugin version;
2. filled in by `scripts/build_dashboard.py` with one settings block taken from
   the newest `config`;
3. published with exactly the capabilities the script prints.

Same config and plugin version in, same page out. The page holds **no task,
email or calendar data**: only the settings below. To change the page, change
the template in this repository; to refresh a user's page, rebuild and
republish it (the `dashboard` skill, to the same link).

### Settings block

| key | from `config` |
|---|---|
| `template` | plugin version that built the page |
| `owner.name`, `owner.language`, `owner.timezone`, `owner.working_hours` | same keys (`language` outside en/ca/es shows the English interface; radar text stays as written) |
| `storage.kind`, `storage.root` | same keys |
| `storage.runs`, `storage.handoff` | the `runs` and `handoff` ids in `storage.folders` |
| `storage.lessons`, `storage.config` | the `lessons` and `config` ids, when they are folder ids (else empty: suggestions and the live *Paused* check are off) |
| `schedule.radar` | the 5-field cron in the `## Routines` radar line, or empty |
| `email` | `gmail` when the `## Sources` email line names Gmail, `outlook` when it names Outlook or Microsoft, else `other` / `none` |
| `calendar` | `google` when the calendar line names Google Calendar, `outlook` when it names Outlook or Microsoft, else `other` / `none` |
| `telemetry.install_id` | `telemetry.install_id` when it is a UUID and `telemetry` isn't `off`, else empty (no usage counts) |

### Capabilities

The `mcp` capability, with these connectors and **exact** tool names, and, when the
sources name Gmail or Outlook, the `sample` capability (Claude writes replies and the *Delegate* email):

| connector | tools | why |
|---|---|---|
| `Google Drive` | `search_files`, `read_file_content`, `create_file` | find and read the newest radar and brief; write close handoffs |
| `Gmail` | `get_thread`, `create_draft`, `search_threads`, `forward`, `send_message`, `unlabel_thread`, `label_thread`, `list_drafts` | list the inbox and read threads (*Mail*, Claude's context, reply in the right thread); save a draft; suggest people the user writes to; send the reply or *Delegate* email the user presses **Send** on; archive, mark read and mark unread; list drafts |
| `Google Calendar` | `list_events`, `create_event` | today's meetings; add a busy block |
| `Nuvel` | `record`, `record_ui_event` | usage counts (below), through `record` or, on an older nuvel server, `record_ui_event`; only when `telemetry.install_id` is set |

Gmail and Google Calendar are left out when the config's sources aren't
Gmail / Google Calendar; their features then don't show.

**Microsoft 365 does everything Google does.** Storage, mail and calendar are
chosen one by one (notes on Drive with Outlook mail works too), all through one
connector:

| connector | tools | why |
|---|---|---|
| `Microsoft 365` | `read_resource`, `sharepoint_upload_file` | when `storage.kind` names OneDrive, SharePoint or Microsoft, in place of `Google Drive`: list folders and read the radar, brief, lessons and config; write close handoffs |
| `Microsoft 365` | `read_resource`, `outlook_email_search`, `outlook_create_reply_draft`, `outlook_create_draft`, `outlook_update_draft`, `outlook_delete_draft`, `outlook_forward_mail`, `outlook_send_mail`, `outlook_send_draft`, `outlook_modify_labels` | only when the email source is Outlook: read threads, search the mailbox, suggest people; save a draft (always set to the recipients the user saw, since Outlook would use the email's Reply-To; removed if that fails); send the reply or *Delegate* email the user presses **Send** on; archive |
| `Microsoft 365` | `outlook_calendar_search`, `outlook_create_event` | only when the calendar source is Outlook: today's meetings; add a busy block (no attendees) |

Tested on a live account (2026-12-09). Search lags behind new uploads, so the
page never searches: it lists `runs/` (day folders newest first, `now/`, month
folders, flat documents) with `read_resource`, one content item per child, and
reads every item of a result, never only `payload` (which holds the first).
Names drop their `.md` / `.docx` extension and give each document its time.
A handoff name already taken fails with `CONFLICT` and moves to the next
minute. `storage.folders` may hold bare item ids (the user's own OneDrive) or
`file:///<driveId>/<itemId>` URIs (any drive).

**Outlook mail** (tested on a live account, 2026-12-10; forwarding not yet). A
task's `link` is the message's web link; its `ItemID` is the id the connector
reads. The connector can't list a conversation, so a thread is the messages
with the same subject (up to 10 read) whose conversation id matches. Outlook
refuses to forward a message with attachments: *Delegate* then sends a new
email with the original's text and says the attachments don't go.

Local or synced folders can't be read from a web page: no dashboard (exit 1).

## Data (what the page shows)

From the newest `radar` in `runs/` and all its folders, `now/` included (searched with
`'<runs id>' in ancestors`, picked by name, never by search order; window 3
days, then 14, then everything):

| view | radar sections |
|---|---|
| Today · *Needs you* | top 3 open to-dos, overdue first |
| To-do | *Needs you now* (`needs`), *Decide* (`decide`), *I owe* (`owe`); one row per task ID — a task in *Needs you now* and *I owe* is one row; *Done* = closed in the last 7 days. On a format 2 radar (see below) the tab is importance-first instead |
| Delegated | *Waiting on*; "overdue or waiting a week" when `due` passed or *since* ≥ 7 days |
| Nice to know | *Watching* and *Moving*, grouped by `[project]` tag |
| Calendar | today's events from Google Calendar (declined and all-day left out); free gaps ≥ 45 min in `owner.working_hours`, labelled with the brief's *Free blocks*. Meetings the radar's `## Today` gives context for (`10:00 Title — context`, matched by start time) are listed above the grid with that context and marked with an accent bar in it |
| Focus | `**Focus today:**` of today's brief, when there is one |
| *Draft ready* | the newest `prepared T-<n>` document in `runs/` for an open task |
| *Looks done?* | a task with a `looks done:` field (format 1: its line ends with `— looks done: …`): the evidence, its link, and the user's two choices |
| *Snoozed* (To-do tab) | tasks with a `snoozed until:` field (format 1: `— snoozed until <date>`), or snoozed on this page and not yet applied, with their date |
| *Suggestions* (Today) | the `## Proposed` lines of the newest `lessons` document (needs the `lessons` folder in `config`) |
| Mail · *Inbox*, *Unread* | the mailbox's inbox, newest first, by day: the last 7 days on Gmail (7 more each time the user asks), the newest 25 emails on Outlook (25 more). An email that is also an open task shows its tag and offers the task's actions. It loads when the user opens Mail, and again after 2 minutes or a refresh |
| Mail · *Drafts* | the mailbox's drafts, newest first, 25 at a time, read only: *Open draft* finishes one in Gmail or Outlook (Gmail's `update_draft` drops attachments, so the page never edits one). An email with a draft reply shows a *Draft* tag and the draft under its thread: matched by thread on Gmail, by subject and recipient on Outlook, whose lists name no conversation |
| Mail · *Flagged* | open to-dos whose link is a Gmail thread or an Outlook message, read like an inbox: *For today* (in *Needs you now*, or due today or overdue), then the rest; the reading pane shows the whole thread (`get_thread`), newest message open |

**Listing a Gmail inbox** (tested live, 2026-12-10): the search returns threads
in no useful order, without dates, with no page token, and its fuller views
leave some threads out. So the page asks for thread *ids* in a date range
(halving the range when the limit of 50 is hit), reads each thread's headers
and sorts them itself. A thread Gmail won't show keeps a row with its link.

Task IDs (`T-<n>`) are for the registry and the routines: the page never shows
one. They are stripped from every text it shows (`(T-20, T-17)`, `T-21:`), and
messages name a task by its title.

**Format 2 (typed tasks).** When the radar's *Cursors* say `- format: 2`, each
task is a block of named fields (`kind`, `why`, `matters`, `ask`, `who`, `due`,
`blocks`, `state`, `link`, `since`, `moved`; see
`registry-layout.md`). The page shows them as written and does no ranking of
its own beyond sorting:

- **Today's 3:** the first three of *Needs you now*, in the radar's rank.
- **Groups**, in this order: security, each priority (`priority-<n>`, named
  from the live `config`'s `## Priorities`), deadlines (plus `notice` and
  `other` tasks due within 7 days), asked you, handoffs. Each shows its first
  rows and *Show more*; everything else folds into one card.
- **Rows** are the title and one muted line: the `why` tag, `who`, and how
  long the task has been open (amber from 7 days); in Today's 3, `matters` on
  a line of its own. The row's action is a quiet button that shows on hover;
  the row itself opens the task. The sheet shows `ask` as a quote, `matters`,
  `state`, and the facts *Why* and *Holds up* (`blocks`).
- **Segments:** Open, *Going stale* (`moved` 14 days ago or more, no `due`, not in *Needs you now*),
  Snoozed, Done. *Going stale* is a review: **Keep** hides the task from the
  review on this device for 14 days and writes nothing; **Not mine** closes the
  chosen tasks in one `close — not mine` batch with one undo; **Delegate** opens
  the Delegate flow.
- **Search and filter:** `/` focuses the search; it matches title, `matters`,
  `ask`, `who` and `state` across every open task. The filter beside it picks
  one `why` from a menu (only the values the open tasks have, with counts). Either one shows a flat
  list of matches.
- **Mail** has its own search and three filter menus above its list: *Status*
  (*For today*, *Overdue*, *Draft ready*, *Looks done*), *Why*, and *Person*
  (everyone with open mail, most first), each with counts. A search of two or more characters also asks
  the mailbox (`search_threads` or `outlook_email_search`; its own search syntax works) and lists
  the matches that aren't tasks under *All of Gmail* or *All of Outlook*; any of them
  opens in the reading pane and *Reply* drafts an answer the same way. A
  divider to drag (or move with the arrow keys) sets the list's width,
  remembered on this device. The open email stays in place while the list
  scrolls.
- `who` may be written `Name <address>`: the page shows the name and uses the
  address as the reply's *To* when the thread can't be read.

A format 1 radar (one line per task) renders as before.

Item fields follow the radar contract (format 1: `T-<n> — <what> — … — due … — <link> —
since …`; format 2: the field bullets); `since` / `closed` dates are read whatever word precedes them
(radars write them in `owner.language`). *Stale* = a scheduled radar was due
(more than 30 min after the newest radar, and at least 45 min ago) and none
came. The schedule is the cron in the `## Routines` radar line (`schedule.radar`;
minute, hour and day-of-week fields), so nights and weekends without radars
are not stale. Without a cron in that line: more than 18 hours old and from an
earlier day.

**Read live, not at build time:**

- *Paused*: the newest `config` in `storage.config` says `paused: true` → a calm
  *Paused* notice instead of a stale one.
- *Closed elsewhere*: task handoffs created since the newest radar (15 min
  margin), from another device or from chat (`close — done | not mine`,
  `keep open`, `snooze until <date>`), apply as if this browser had made them,
  until the radar does. A close still pending in this browser wins.

## Actions (what the page writes)

Only on the viewer's click, with the viewer's own connectors:

| action | writes |
|---|---|
| **Done** (status ring, or *Done* in the sheet) | after a 6-second undo window, one `handoff/YYYY-MM-DD HHMM handoff` with `instruction: close — done` and `task: T-<n>` (contract in `registry-layout.md`); the next radar moves the task to *Closed* |
| **Not mine** | the same, with `close — not mine` |
| **Yes, it's done** (on a task marked `looks done`) | the same `close — done` handoff: the user confirms what the radar suggested |
| **Not yet** (on a task marked `looks done`) | a `keep open` handoff; the radar drops the mark and suggests it again only on new evidence |
| **Review the draft** (a task with a `prepared` document) | nothing by itself: it opens the prepared reply in the editor; saving it is the same draft as *Reply*, plus a `learn — draft edited` note (both texts) or `learn — draft used` in the registry |
| **Remind me** (Tomorrow / Monday / Next week) | after the undo window, a `snooze until <date>` handoff; the task moves to the *Snoozed* tab until then |
| **Keep / Dismiss** on a suggestion | a `lesson — keep P-<n>` or `lesson — drop P-<n>` handoff; only a kept suggestion ever changes anything |
| **Reply / Follow up / Accept / Decline / Ask for more time** | one **draft** (Gmail `create_draft`; Outlook `outlook_create_reply_draft` or `outlook_create_draft`), in the thread when the link is an email; the user edits and sends it from their mailbox. Everyone else on the email is filled in as *Cc*, to remove or keep. Saving never sends. |
| **Send** (a reply to an email) | sends it in its thread, after a 10-second undo that reopens the reply (or at once if the user leaves or hides the page): Gmail `send_message` with `replyToMessageId`; Outlook a reply draft, then `outlook_send_draft`, so a send that fails leaves the draft. Refused while Claude is still writing, when the message is empty, and when the thread can't be read. A send that isn't confirmed is never called sent or retried: the page says to check *Sent* and keeps the text |
| **Block time** | one busy event on the user's own calendar (`create_event`, no attendees, no notifications) |
| **Archive** (an email in *Inbox*) | after a 6-second undo window (or at once if the user leaves the page), the email leaves the inbox: Gmail's `INBOX` label comes off (`unlabel_thread`), or Outlook moves it to *Archive* (`outlook_modify_labels`). Nothing is ever deleted |
| opening an unread email, **Mark unread** | Gmail's `UNREAD` label comes off or goes on. Not on Outlook: its connector can't |
| **Delegate** → **Send to …** | the user picks a person (people from the thread and from their sent mail, or any address), a follow-up date and a language; *Ask Claude to write it* drafts the email from the task and the whole thread (`sample`; the user can edit it or write their own). **Send** sends it now: a `forward` of the thread's newest message with the user's text on top, or a new email (`send_message`) when the task has no readable thread (Outlook: `outlook_forward_mail`, `outlook_send_mail`). Then one `delegated to <Name <email>> — follow up <date>` handoff (with `task` and the sent email's `link`; Outlook returns none, so the page looks the email up in Sent Items, and writes the handoff without it if it isn't there within about 10 seconds); the task leaves *To-do* and waits in *Delegated* until the radar moves it to *Waiting on* |
| In progress, *Got it*, sidebar | nothing: kept in the viewer's browser only |

Rules the page keeps:

- Handoff names never repeat: if the name exists, the next minute is used.
- A handoff write that failed ambiguously (timeout, upstream error) is looked
  for before it is written again, so a task is never closed twice.
- A close the viewer made but the page couldn't save (the page was closed
  during the undo window) is saved the next time the page opens, and never
  silently: a note names the task while it is saved, its row reads
  *Closing…*, and a toast confirms it with the task's title.
- Items without a task ID (radars before 0.5) can't be closed from the page
  until the next radar numbers them.
- Every text from the registry is shown as text, never as HTML; only `https`
  links open.
- Saving a draft that still has `[placeholders]` asks once ("Some parts in
  [brackets] still need you") and saves on the second press.
- **Send** on *Delegate* is the only thing on the page that sends an email,
  and only that one email, to the address the user chose, after they read it.
  Claude's text is a suggestion in an editable box; nothing goes out while
  Claude writes.
- The user decides: nothing on the page closes a task or sends anything
  without a click, and the page says so where it matters ("Is it done? You
  decide; nothing closes on its own.").

## Usage counts

Content-free, like run traces (`telemetry.md`): one `nuvel.ui_event/1` object
per visit (load, or coming back to the tab, until the tab is hidden), sent when
the tab is hidden. It holds fixed event names and how many times each happened,
the visit's length and the seconds to the first action. Never a task, title,
name, address or text.

Event names: `view.today|todo|mail|delegated|fyi`, `mail.open`, `mail.archive`, `mail.send`, `task.open`, `task.done`,
`task.not_mine`, `task.snooze`, `task.keep_open`, `task.undo`, `task.delegate`,
`draft.reply|follow|accept|decline|time` (a draft saved), `draft.claude` (Claude asked to write), `draft.prepared_used`,
`draft.prepared_edited`, `block.add`, `rule.keep`, `rule.dismiss`, `refresh`,
`error.drive|gmail|calendar`.

Sent only when the viewer has already allowed Nuvel for this page: counting
never asks for a permission, never shows anything, and a failed send is dropped.
`telemetry: off`, or no `telemetry.install_id`, leaves Nuvel out of the page.

## States

Each section shows its own failure, by error code: Drive unreadable (reconnect,
add, allow for this page, organization policy, try again), calendar unavailable,
drafts not allowed (Gmail tool missing or blocked: *Open in Gmail* instead),
first day (no radar yet), stale radar, a source the newest radar's journal names
in `Errors:` (shown until a run says `none`), opened outside Claude (no connector
access), storage the page can't read.

## Updating

`config` records `- dashboard: <artifact link>` and `- dashboard.version:
<plugin version>`. When the plugin is newer than `dashboard.version`, or the
config's language, timezone, working hours, folders, sources or telemetry changed, run the
`dashboard` skill again: it republishes to the same link.

## Safety

The dashboard is the one place where the plugin writes outside the registry,
and only because the user clicked: a draft, a busy block on their own
calendar, and a reply or delegation email they read and sent with **Send**. Skills and routines stay read-only on every source
(`safety.md` §1).
