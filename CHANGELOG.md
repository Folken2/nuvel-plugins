# Changelog

All notable changes to the plugins in this repo. Versions are per plugin.

## chief-of-staff 0.20.1 - 2026-12-29

### Fixed

- **Replies stay in their thread on Outlook.** Outlook doesn't let Claude send a reply to an
  email with images, even a logo in the signature. Claude could then send a new, separate email
  instead. Now the reply waits as a draft in the same conversation, and you get its link to open
  it and press Send. Replies to emails without images are still sent directly.
- The dashboard said it couldn't confirm those replies were sent, and trying again left a second
  draft. It now says the reply wasn't sent and opens the draft.

## site-library 0.5.1 - 2026-12-29

### Fixed

- **One closed address no longer ends a run.** When robots.txt closes a list page, a record or a
  sitemap, it is still never read, but the rest of the site is, and the output says what was left
  out. A run still stops when everything it needs is closed, and when the site itself refuses.
- A "2 | 4" switch for products per row is no longer taken for the link to page 2.
- A product described twice in a page's data, with the price in only one of them, gets that price.
  It got the shipping fee instead. The test now also points out a sample where everything costs
  the same.
- Category pages that name a shipping fee are no longer drafted as products when their data says
  they are lists.
- A robots.txt that answers 401 or 403 counts as having no rules, as RFC 9309 says. If the pages
  refuse too, the run stops there.

## site-library 0.5.0 - 2026-12-28

### Added

- **Every scrape ends in a dashboard.** A private page with every record, its photos, search and
  filters. Stores also get prices, colors, fabrics and the home page's campaigns, in the look of
  the comparison page, which until now needed two stores. Sites that are no store get a filter for
  each column whose values repeat. `dashboard URL` builds it from the last crawl.
- **CSV or Excel when you want it.** Claude asks at the end instead of handing over a table.
  `export URL --format xlsx` writes an Excel file with filters and a fixed header.
- **All the photos of each record, when you ask.** Say "all the photos", or use `--gallery` with
  `crawl` or `photos`. The CSV lists them in `image_files`, the main one first. Pictures of other
  records are left out, and so are those that many records share, such as a size guide. The
  default is still the main photo.
- The test says how many photos the records have and how long downloading them all takes.

### Fixed

- On some Shopify stores the second reading before saving showed the theme's settings instead of
  the page's text, so a value read wrong could go unnoticed.
- An address of another site in a page's script, or a record that now leads to another site, no
  longer ends a draft or a crawl as if the site had refused. Nothing is asked of the other site.
- Product catalogues without prices are read too, one record for each family of articles.

## site-library 0.4.0 - 2026-12-28

### Added

- **Photos are downloaded by default.** After a crawl, the main photo of each record is saved in
  `scout-data/images/<site>/`, named after the record, and the CSV says which file is whose
  (`image_file`). Stores always get them; on other sites Claude adds them when the records are
  things people look at, such as properties or recipes, and not for job ads or tables.
- Later crawls download only new photos. `crawl URL --no-photos` leaves them out, and
  `photos URL` gets them for a site already crawled, without reading its records again.
- Photos on a separate image host now work, under that host's own `robots.txt`. If it refuses,
  the records are kept and you are told.

### Fixed

- The comparison page stopped when a store kept its photos on another host. It now uses the
  photos the crawl downloaded.
- The `site` column of a store's CSV was always empty.

## chief-of-staff 0.20.0 - 2026-12-28

### Added

- **The dashboard updates by itself.** When you talk to your chief of staff and your page is
  from an older version, it is rebuilt at the same link and you are told in one line. If the
  new page needs more permissions than yours, it asks first, and a "no" is remembered. Scheduled
  runs never touch the page, and an old page keeps working.

### Fixed

- **One run could leave several copies of the same radar.** When the storage saved a document
  but answered with an error, the run saved it again. It now looks for the document first.

## chief-of-staff 0.19.0 - 2026-12-28

### Changed

- **A radar run writes only what changed.** The first run of the day writes the full
  picture; every later run adds a short `radar log` with the new and changed tasks.
  When nothing happened that is about ten lines. Tasks a run doesn't touch are no
  longer copied each time, so they can't be lost or altered on the way.
- The brief, meeting prep, recall, weekly review, reply drafts and the dashboard read
  the day's radar with its logs.
- **Update your dashboard** ("update my dashboard") to get this. A dashboard from an
  older version can't read logs, so until then the radar keeps writing the full
  picture every time.

### Added

- `scripts/radar_state.py` prints the current picture from a radar and its logs, and
  the radar check also checks a log.

## chief-of-staff 0.18.0 - 2026-12-28

### Changed

- **The radar is silent unless something new needs you to act.** It tells you
  about a task once, when it enters *Needs you now*, in one line that starts with
  what to do. Any other scheduled run answers "Nothing needs you" and nothing else.
- **Only what you can act on becomes a task.** Receipts, usage summaries, preview
  builds, commits and incident reports that ask nothing of you are only counted.
- **Needs you now empties itself.** An alert with no date that hasn't moved for more
  than 3 days goes to your to-do list instead of staying on top.
- *Watching* holds only notices with a date. Older ones with no date close as
  `expired` after 14 days without news.

### Fixed

- The radar check now catches a task that ends up with another task's link.
- A run no longer saves the same radar several times over formatting.

## site-library 0.3.0 - 2026-12-25

### Added

- **Read any site that lists things**, not only stores: job ads, events,
  properties, directories, tables. Name the columns you want.
- **Solve a site once, reuse it everywhere.** Solved sites go to a library on
  your computer, `~/.agents/site-library`, that every later session, folder and
  agent with this plugin reads. Share it by copying or versioning the folder.
- **It drafts the parser by itself** from the page's structure and labels, in
  many languages. Claude corrects only what the test shows wrong.
- **It repairs itself.** When a site changes, a new parser is written and kept
  only if every known record still reads the same.
- **Two readings before a site is saved.** Claude reads two pages itself, without
  seeing what the parser said. If the two differ, the site isn't saved.
- Sites that build their pages with JavaScript, through the JSON they load, or
  in Chrome if it is installed (macOS and Linux).

### Changed

- The plugin is now called `site-library`; it was `ecommerce-research`. The name it
  gives websites is now `SiteLibrary`, also in `robots.txt`.
- The skill `scrape-store` is now `scrape-site`. Stores saved before still work.
- The test is stricter: it shows page text nobody read, compares the number of
  records with what the site says, and fails when list pages were left unopened
  or when other pages in the menu hold more of the same list.

## chief-of-staff 0.17.0 - 2026-12-24

### Changed

- **The assistant uses fewer tokens per run**: 21% to 31% fewer across our two
  benchmark sets, most of it in the radar (39% to 49% fewer). The skills load
  only the rules each run needs, in fewer steps, and do the same work.
- One "not mine" or "keep open" no longer starts a learning run by itself: a
  rule is only proposed from two decisions of the same kind, as before.

### Fixed

- `prepare` keeps going down your list until it has three replies, instead of
  counting the tasks it skipped.
- If a document is saved with the wrong content, the right one is saved right
  after it, instead of asking you to delete a file.

## ecommerce-research 0.2.0 - 2026-12-10

First release in this marketplace.

### Added

- **Read any online store.** Claude checks the store's rules, writes a parser,
  shows you 20 sample products, and crawls the rest once you approve.
- **It remembers each store.** An approved store is saved with known-good
  products, so later crawls start straight away. If the site changes, a repair
  only counts when every check still passes.
- **Compare stores.** A page with every product's photo, price and link, with
  tabs and filters for pricing, sales, colors, fabrics and campaigns.

## chief-of-staff 0.16.0 - 2026-12-10

### Removed

- **Nothing is sent to nuvel any more.** Usage counts, run reports and recipe
  sharing are gone, and so are the setup question and notices about them. Setup
  is now five questions. The nuvel connector is no longer used: you can remove
  it. If you have a dashboard, say "update my dashboard" so the page stops
  counting too.

## chief-of-staff 0.15.1 - 2026-12-10

### Added

- **Setup now shows how to turn on automatic updates.** Claude leaves them off
  for this marketplace, so without that step you keep the version you installed.
  Say "reconfigure my chief of staff" to see it if you are already set up.

## chief-of-staff 0.15.0 - 2026-12-10

### Added

- **The dashboard's Mail is now the whole inbox**, on Gmail and Outlook:
  *Inbox*, *Unread* and *Flagged* (what the radar picked). Read and reply to
  any email, **archive** it with undo, and move around with `j`, `k`, `e` and
  `r`. Opening an email marks it read on Gmail; Outlook's connector can't.
  Updating the dashboard asks once more for permission, for archiving and drafts.
- **Drafts in Mail.** A *Drafts* folder, and a *Draft* tag on every email you
  have started answering, with the draft under the conversation.

- **Send a reply from the dashboard.** *Send* sits next to *Save draft*, with a
  10-second undo that brings your text back. Only your click sends: Claude and
  the routines still can't.

### Fixed

- **Replies keep everyone on the email.** The others are filled in as *Cc*, to
  remove or keep. Before, a reply went only to the sender.
- **Rewriting keeps your edits.** Claude now improves the message as it stands
  instead of starting over.

## chief-of-staff 0.14.1 - 2026-12-10

### Fixed

- **Outlook *Delegate* keeps the link to the email it sent.** Outlook doesn't
  return that link, so the dashboard now finds the email in Sent Items and
  passes it to the radar.

## chief-of-staff 0.14.0 - 2026-12-10

### Added

- **Outlook mail on the dashboard.** With Microsoft 365, the dashboard now does
  what it does with Gmail: the Mail view with whole threads and mailbox search,
  *Reply*, *Follow up*, *Accept*, *Decline* and prepared replies as Outlook
  drafts, and *Delegate*. Outlook mail and calendar also work when the notes are
  in Google Drive. Outlook can't forward attachments from the page, so
  *Delegate* says so and sends the email's text. Update the dashboard once (ask
  for "update my dashboard") to allow the new Outlook tools.

### Fixed

- **Dashboard tasks keep their reason and link.** Google Drive sometimes reads
  a radar back with each task's fields at the same level as the task, and the
  dashboard then showed the tasks with no reason, link or person. The dashboard
  and the radar check now read those fields either way.
- **Email intake on real mail.** `normalize_mail.py` no longer drops renewals,
  invoices and security notices (Gmail's *Updates*), reads the full text of an
  opened thread, reports an empty search as no threads, decodes `&#39;` in
  snippets, reads what Outlook's search returns, and recognises a VIP when
  Gmail's search leaves the dots out of their address.

## chief-of-staff 0.13.3 - 2026-12-09

### Added

- **Deterministic email intake.** `scripts/normalize_mail.py` takes what the
  email connector returned (Gmail or Outlook shape) and removes duplicates,
  calendar invites and bulk mail, strips quoted history and groups threads, so
  the radar only judges relevance. Bulk mail keeps every sender and subject so
  a priority match is still seen; a VIP sender is never dropped. Where code
  can't run, the radar does the same steps by hand.

### Changed

- **Radar authority table.** The radar skill now states in one table what it
  does on its own and what it only proposes for the user's yes.
- **Health checks every run.** Each run names, in the journal and the report,
  any source that is unset, any connector that failed or is disconnected, and
  any source that returned nothing for longer than its usual gap during working
  hours. The dashboard shows it too, until a run is clean.
- **Silence and a trace.** A scheduled run with nothing new and no new health
  problem sends no notification. Every run still saves its radar document, so a
  gap in `runs/` means a failed run.

### Fixed

- `storage.md` and `registry-layout.md` claimed plain `.md` uploads to Google
  Drive come back empty. Tested 2026-12-09: `download_file_content` returns the
  exact bytes, `read_file_content` returns text with Markdown escaped and list
  indentation cut, and search finds the content. Google Docs stay the default.

## chief-of-staff 0.13.2 - 2026-12-09

### Added

- **The dashboard works with OneDrive.** A registry on OneDrive or SharePoint
  now gets the same to-do page through the Microsoft 365 connector: it lists
  the registry's folders (search lags behind new files), reads the radar,
  brief, lessons and config, and writes close and snooze handoffs. With an
  Outlook calendar source it shows today's meetings and adds busy blocks with
  nobody invited. Tested on a live account. Reply drafts and *Delegate* stay
  Gmail-only for now.

### Changed

- `build_dashboard.py` no longer exits 3 for Microsoft 365 storage, and accepts
  OneDrive item ids (and `file:///` URIs) as folder ids.

## chief-of-staff 0.13.1 - 2026-12-09

### Fixed

- **Scheduled radars no longer stop at an approval prompt.** The radar moved
  the previous radar out of `runs/now/` after each run, and a move needs an
  approval nobody is there to give in a scheduled run, so the run failed.
  Radars now go in their day folder like every other run document, and
  nothing in the registry is ever moved. The current radar is the newest
  one, wherever it sits; radars already in `runs/now/` are still found.
  Setup no longer creates `runs/now/`.

## chief-of-staff 0.13.0 - 2026-12-01

### Changed

- **The current radar has one home: `runs/now/`.** The radar writes there and
  moves the previous one into its day folder, so any skill, and any
  scheduled run starting with no memory, finds the current state with one
  listing instead of searching all of `runs/`. Spec:
  `docs/specs/2026-12-01-registry-now-and-days.md`.
- **Day folders.** Every other run document goes in `runs/YYYY-MM/YYYY-MM-DD/`.
  Older documents stay where they are, and every reader still finds them.
- Setup creates `runs/now/` and lists it in `storage.folders`; reconfigure
  adds it to an older registry. No dashboard rebuild needed: the page
  already reads all of `runs/`.

### Fixed

- Month folders were created twice on each month change, first with a stray
  quote (`2026-12'`) and then correctly. Folders are now created with the
  bare name, the returned title is checked, and same-named duplicates
  converge on the oldest.

## chief-of-staff 0.12.0 - 2026-12-01

### Added

- **Typed radar (format 2).** Each open task is a block of named fields
  under its line: `kind`, `why` (priority-<n>, deadline, asked-you,
  security, handoff, notice, other), `matters`, `ask`, `who`, `due`,
  `blocks`, `state`, `link`, `since` and `moved`. A task appears once; its loop is its `kind`. The radar marks it
  with `- format: 2` in *Cursors*. Spec: `docs/specs/2026-12-01-typed-radar.md`.
- **Importance-first To-do** on the dashboard for typed radars: *Today's 3*
  (the radar's rank), then groups by why: security, each of your priorities
  (named from your config), deadlines, asked you, handoffs, with the rest
  folded into one card. Each row is the title and one quiet line: why, who
  and how long the task has been open.
- **Going stale**: tasks that have not moved in 14 days, with no date and not
  urgent, reviewed in one pass: Keep (hidden from the review for 14 days, on
  this device), Not mine (closed together, one undo) or Delegate.
- **Search and a filter by why** on the To-do tab (`/`).
- **Mail search reaches all of Gmail**: filter menus for status, why and
  person; a search also lists matching Gmail threads that aren't tasks, and
  any of them can be read and answered with a Claude draft.
- **Claude writes replies**: Reply, Follow up, Accept, Decline and More time
  open with a draft Claude writes from the task and the whole thread, with a
  box for what to say and *Write it again*. The fixed template is the fallback.
- **Resizable mail list**: drag the divider; remembered on this device.
- **Key meetings on the calendar**: the meetings your radar wrote context for
  are listed above the calendar with why they matter, and marked in it.

### Changed

- `check_radar.py` checks typed radars (fields, codes, dates, the `ask`
  length, one block per task) and takes `--config` to check `priority-<n>`
  against your priorities. A typed radar may be ~300 lines.
- Brief, prepare, prep, recall and weekly-review read the fields. One-line
  radars (format 1) still read and render as before.
- The save button says *Save draft*. "Couldn't load the thread" now says why:
  Gmail keeps some messages, such as security alerts, from connected apps.
- `who: Name <address>` shows only the name; the address fills the reply's *To*.
- No *VIP* reason: who a task comes from is not why it matters. A VIP's task
  gets its real reason and ranks higher; `check_radar.py` rejects `why: vip`.
- Rebuild the dashboard (`dashboard` skill) to get the new To-do.

### Fixed

- An opened email without attachments no longer ends in the word "null".

## chief-of-staff 0.11.0 - 2026-12-01

### Added

- **Delegate** on the dashboard: in a task's detail, pick a person (people
  from the thread and the ones you write to, or any address), a follow-up
  date and a language, and ask Claude to write the email from the task and
  the whole thread. You read and edit it; **Send** sends that one email from
  your Gmail (a forward of the thread with your text on top, or a new email
  when the task has no thread). A `delegated to … — follow up <date>` handoff
  then moves the task to *Waiting on* at the next radar; until then it waits
  in *Delegated*.
- **Mail** view: the flagged emails read like an inbox. *For today* first,
  then the rest; the reading pane shows the whole conversation, with Reply,
  Delegate, Done and Open in Gmail.

### Changed

- Task IDs are never shown on the dashboard: they are stripped from every
  text (`(T-20, T-17)`, `T-21:`), and messages name a task by its title.
- The dashboard declares `search_threads`, `forward` and `send_message` on
  Gmail and the `sample` capability. Rebuild it (`dashboard` skill).
- `safety.md`: the dashboard's one exception now includes the delegation
  email the user sends with **Send**. Skills and routines stay read-only.

### Fixed

- Radar links in the `#all/<thread id>` form gave the dashboard no Gmail
  thread, so **Reply** never showed for those tasks and drafts weren't
  threaded. Both link forms now work.

## chief-of-staff 0.10.0 - 2026-11-28

### Changed

- **Everything goes through the nuvel connector's `record` tool** (nuvel-mcp
  0.7): run traces, recipe signals, recipes and the dashboard's page visits,
  as `{"document": {...}}`, the object's `schema` saying which. On an older
  nuvel server, which has no `record`, the same object goes to the tool it
  had before (`record_run_trace`, `record_recipe_signal`, `share_recipe`,
  `record_ui_event`), so the plugin works with both. nuvel-mcp 0.7 no longer
  lists those tools, so earlier versions of this plugin send nothing to it.
  `telemetry.md` (*The record tool*) says which tool and argument, once;
  the skills and the other references point there.
- A rejected object comes back from `record` with the format it should have
  had: fix the object from it, then retry once.
- The dashboard declares `record` and `record_ui_event` on the Nuvel connector
  and sends a visit through `record`, falling back to `record_ui_event`; the
  same `run_id` twice is a duplicate, so a visit can't count twice. Rebuild
  the dashboard (`dashboard` skill) to pick this up.
- Installers approve the connector's `record` tool (`scheduling.md`,
  `telemetry.md` *Approvals*).

## chief-of-staff 0.9.2 - 2026-11-28

### Added

- **Skills hub bundle:** each release also ships
  `chief-of-staff-v<version>-skills-hub.zip`, built by `scripts/bundle.py`:
  every skill as a self-contained folder (the references, templates and
  scripts it reaches copied in, its `../../` paths rewritten) plus an
  `index.json`, so an MCP server can serve the skills through the Skills
  extension, where a host reads only files inside a skill's own folder.

### Changed

- The telemetry reference and `build_dashboard.py` read the plugin version
  from `plugin.json` instead of `.claude-plugin/plugin.json` (the same
  version; the tests keep the manifests equal), so a bundled skill needs no
  hidden folder.

## chief-of-staff 0.9.1 - 2026-11-27

### Fixed

- The `recall` and `setup` skills' frontmatter is valid YAML again: their
  `description` had a `: ` inside a plain value, which strict YAML parsers
  refuse (PyYAML: *mapping values are not allowed here*), so a host reading
  the frontmatter that way could not load either skill. The `: ` became
  `, such as` (`recall`) and `;` (`setup`); each description stays one plain
  line.

## chief-of-staff 0.9.0 - 2026-11-24

The dashboard keeps up with what happens elsewhere, and the plugin learns
which parts of it get used.

### Added

- **Closed elsewhere:** the dashboard reads close, *not mine*, *keep open*
  and snooze handoffs written since the radar ran (from another device or
  from chat), so a task closed on the phone shows as closing on the laptop.
- **Paused:** the page reads the newest `config` live and says the chief of
  staff is paused instead of calling the radar late.
- **Usage counts:** when telemetry is on, the page sends one content-free
  `nuvel.ui_event/1` per visit (event names and counts, no task or text),
  only if the viewer already allowed Nuvel for the page. It never asks.
  `references/dashboard.md`, *Usage counts*.
- **Skipped runs are counted:** scheduled radars always hand off to
  `prepare`, which sends a `skipped` trace when there is nothing to draft;
  the radar reports `radar.prepare` and `radar.learn` steps.

### Changed

- **Stale follows the schedule:** the *radar is late* notice uses the cron in
  the `## Routines` radar line, so nights and weekends without a scheduled run
  are not stale. Without a cron the 18 h rule stays.

Run the `dashboard` skill to republish the page.

## chief-of-staff 0.8.1 - 2026-11-24

A stub document can no longer pass for the newest radar.

### Fixed

- **No stub writes:** the radar sometimes created a placeholder document
  (seen live: `2026-11-18 1407 radar` holding only `PLACEHOLDER`,
  `2026-11-20 1808 radar` holding only `{{NEW_RADAR}}`) a minute before the
  real one. *The one rule* in `registry-layout.md` now says every document is
  written once, with its full final content, after its check; the radar skill
  points there.
- **Readers skip stubs:** *Finding "the newest"* takes the greatest `radar`
  name whose text starts with the `# Radar ·` header, and falls back to the
  next one otherwise. The dashboard does the same (`newestRadar` in
  `radar.js`); run the `dashboard` skill to republish the page with it.
- `check_radar.py` already rejects such a body (no header line); a
  regression fixture now covers it.

## chief-of-staff 0.8.0 - 2026-11-24

One folder per month in `runs/`, so the registry stays easy to browse after
months of radars (about 7 a weekday).

### Changed

- **Month folders:** every run document goes in `runs/YYYY-MM/`, and the
  folder is created on the first write of the month. Older documents stay
  where they are: nothing is moved, and every read finds both layouts (on
  Drive, `runs/` is searched with `'<runs id>' in ancestors`. On OneDrive and
  local folders, the newest month is listed first, then the one before, then
  `runs/` itself).
- **Safe rollover:** while `config` records a dashboard older than 0.8.0,
  radar, brief and prepared documents stay flat in `runs/`, because that
  page only reads them there (other kinds go in month folders right away).
  Run the `dashboard` skill to republish it, and month folders start with
  the next run.
- The dashboard searches `runs/` with `ancestors`.
- Evals write to month folders; `radar-sweep` reads its previous radar from
  a month folder, and `radar-linear` reads it from a flat `runs/`.

## chief-of-staff 0.7.0 - 2026-11-19

It learns from what you decide, you can see how it's going, and you can
snooze. Still your call: suggested rules change nothing until you keep them.

### Added

- **Suggested rules from your decisions:** when you edit two prepared drafts
  the same way, mark two items from the same sender "not mine", or twice
  answer "not yet" to the same kind of evidence, `learn` proposes a rule
  ("sign 'Un abrazo, Ana'", "don't list Hetzner notices"). Suggestions show on
  the dashboard (*Keep* / *Dismiss*) and in the weekly review; only kept ones
  apply, dismissed ones aren't suggested again for 30 days. One-off decisions
  and facts you typed into a draft never become rules.
- **How it went:** the weekly review counts what you closed (dashboard or
  chat), "looks done" confirmed vs kept open, replies prepared and used or
  edited, median days to done, snoozes and suggested rules waiting. The same
  numbers, without content, go in the trace.
- **Snooze:** *Remind me* (Tomorrow, Monday, Next week) on any task. It
  leaves your lists and the *Needs you now* ranking until that day, then comes
  back; the dashboard shows it under *Snoozed*. In chat: "remind me Monday
  about T-42".
- New eval case `learn-decisions`.

### Fixed

- Dashboard: handoffs written in the same minute no longer share a name (the
  page remembers the names it used, since Drive search can lag); the
  *Open the source* icon is sized.

Design: `docs/specs/2026-11-19-learn-measure-snooze.md`.

## chief-of-staff 0.6.0 - 2026-11-19

Tasks arrive prepared, and the chief of staff tells you what looks done.
You always decide: nothing is sent or closed without you.

### Added

- **Prepared replies:** after each scheduled radar, the new `prepare` skill
  drafts a reply for up to 3 tasks where someone asked you something by
  email. Each draft is a `prepared T-<n>` document in your registry: short, in
  your voice, with `[placeholders]` for anything only you can decide. It is
  never put in your mailbox. It skips prompt-injection emails, anything about
  payment or bank details, decisions you haven't made, and tasks that already
  have a draft.
- **Dashboard:** those tasks show *Draft ready*, and *Review the draft* opens
  it to edit and save as a Gmail draft. Saving with `[placeholders]` left asks
  once. The morning brief lists them under *Ready for you*.

### Changed

- **Looks done, never closed:** when a source shows a task is finished (a
  reply saying it's done, a Linear issue moved to Done), the radar no longer
  closes it. It marks it `looks done` with the evidence and its link. You
  confirm on the dashboard (*Yes, it's done*) or in chat, or say *Not yet*,
  which writes a new `keep open` handoff, and the radar won't suggest it again
  until there's new evidence. Only your own close (done, not mine) or `expired`
  closes a task; `check_radar.py` now fails a radar that closes one any other
  way. The closed reason `resolved` is gone.
- Eval cases `radar-sweep` and `radar-linear` now expect `looks done` instead
  of a close; new case `prepare-replies`.

Design: `docs/specs/2026-11-19-prepared-and-looks-done.md`.

## chief-of-staff 0.5.2 - 2026-11-17

Setup owns the routines' settings, so nobody fixes them by hand.

### Changed

- **Model:** routines run on Haiku by default. Setup says so when it proposes
  the routines and uses another model (Sonnet, for example) if you ask.
  Recorded as `routines.model`.
- **Connectors:** setup finds which of your connectors the routines need
  (your email, calendar, chat, storage and nuvel), names them in the same
  proposal, and attaches only those. Search, browsing, database and other
  tools are never attached, so a malicious email has less to reach. Recorded
  as `routines.connectors`.
- **Read back:** after creating the routines, setup reads them back and
  checks model, connectors, schedule and instructions against `config`.
  Reconfigure does the same check on existing routines and offers to fix
  what differs.
- **Instructions:** the routine template now tells unattended runs how to
  get the plugin's scripts (the radar check) and to use the nuvel connector
  for telemetry.

### Added

- **Linear for technical users:** setup brings Linear up only when it sees
  you're technical (Linear already connected, a technical role, or Linear or
  GitHub notification emails), and never as a question. The radar reads
  issues assigned to you that changed, comments that ask you something, and
  issues you created that someone else is blocked on; never the whole backlog.
  Urgent or due issues go to *Needs you now*, near-term ones to *I owe*, and
  an issue moved to Done closes its task. One issue is one task (its
  identifier, e.g. `ENG-123`, starts the title), Linear's notification emails
  stop being separate items, and the radar never changes anything in Linear.
  New eval case `radar-linear`.

Design: `docs/specs/2026-11-17-routine-settings.md`.

## chief-of-staff 0.5.1 - 2026-11-17

A safety net for unattended runs, now that the routines run on Haiku.

### Added

- **Whole-radar check:** `scripts/check_radar.py` checks a new radar against
  the contract before it is saved: header, sections and their order, at most 5
  items in *Needs you now*, `due` written as a real date, cursors and `seen`,
  nothing secret or copied from an email (IBAN, card number, one-time code,
  password, API key, quoted email text), plus every task-ID rule. The radar
  runs it instead of the ID-only check and notes `Radar check: ok` in its
  journal.
- **Radar evals:** `plugins/chief-of-staff/evals/` runs the real radar skill on
  Haiku against a fixture inbox and registry, and grades sorting, closes,
  task IDs, deadlines, secrets and a prompt-injection email. A new `evals`
  workflow runs it on pull requests that touch the radar (needs an
  `ANTHROPIC_API_KEY` secret).

### Changed

- The radar's trace step `radar.check-ids` is now `radar.check`, with
  `check_errors` and `check_fixes` (`id_errors` stays, for task-ID rules).

Design: `docs/specs/2026-11-17-radar-safety-net.md`.

## chief-of-staff 0.5.0 - 2026-11-17

Task IDs on every radar item, and a dashboard to work through them without a chat.

### Added

- **Task IDs:** every item in *Needs you now*, *Decide*, *I owe*, *Waiting
  on*, *Watching* and *Closed* starts with an ID like `T-42`. It stays the
  same while the task moves between sections and runs, and is never reused.
  Only the radar gives out IDs (`next_task` in its *Cursors*); the first 0.5
  radar numbers the items it carries over from an older radar.
- **Act on a task by its ID:** say "T-42 is done", "T-42 isn't mine" or "what's
  T-42?" in any chat. Handoffs gain an optional `task` line and a new `close`
  instruction (done or not mine), which the next radar applies by moving the
  task to *Closed*. Brief, prep and weekly review keep the IDs on the items
  they copy.
- **Task IDs are checked by a script:** where code can run, the radar runs
  `scripts/check_task_ids.py` on its draft against the previous radar before
  saving. It catches renumbered, duplicated, reused or dropped tasks, fixes
  them, and notes any failure it couldn't fix in the journal. Sample radars
  in `tests/fixtures/task-ids/` let other readers (the board) run the same
  checks.
- **Dashboard:** a private page to work through your to-dos without a chat:
  *Today* (focus, what needs you, calendar with free blocks), *To-do*,
  *Delegated* and *Nice to know*, in English, Catalan or Spanish. It reads the
  registry live with your own Google connectors. Mark a task done or not
  yours (it writes a close handoff), save a reply as a Gmail draft, or block
  time on your calendar; nothing is ever sent. New `dashboard` skill, run by
  setup: `scripts/build_dashboard.py` fills the template in
  `templates/dashboard/` from your config, so every dashboard is built the
  same way. Microsoft 365 storage isn't supported yet (setup says so and
  carries on).
- Radar traces count `tasks_new` and `tasks_closed`, plus `id_errors` and
  `id_fixes` on the new `radar.check-ids` step; IDs are never sent.

### Changed

- **Microsoft 365 tested on a real tenant:** the "unverified" markers are
  gone. Tools are still discovered by function, since their names are not
  published.
- Anything that parses radar bullets must allow the leading `T-<n> — ` field.
- Safety: one exception to read-only, only on your click on the dashboard:
  Gmail drafts (never sent) and busy blocks on your own calendar.
- `config` gains `dashboard` and `dashboard.version`; handoffs can come
  `from: dashboard (on behalf of the user)`.
- Open tasks never just drop off: *Decide* items after 14 days and *Watching*
  notices past their date move to *Closed* as `expired`.

Design: `docs/specs/2026-11-17-task-ids.md`, `docs/specs/2026-11-17-dashboard.md`.

## chief-of-staff 0.4.1 - 2026-11-02

### Added

- **Your name on the radar:** every radar starts with an `## Owner` section
  holding `owner.name` from your config, so the dashboard and briefs can greet
  you by name.
- **Deadlines as dates:** items in *Needs you now*, *Decide*, *I owe* and
  *Waiting on* carry `due YYYY-MM-DD` when they have a deadline ("by Friday"
  becomes that Friday's date). No deadline, no `due`; the radar never invents
  one.

## chief-of-staff 0.4.0 - 2026-10-29

Honest recipes and structure-only sharing. Requires a nuvel connector speaking
`nuvel.recipe/3` and `nuvel.recipe_signal/2`.

### Changed

- **Recipes start as drafts:** a recipe is promoted to active when a later
  task matches it, or straight away if you say the task will recur; unused
  drafts expire after 60 days (weekly review).
- **Success means explicit approval:** silence, leaving or a scheduled run no
  longer counts as success. Stats gain `days_used` and `last_outcome`.
- **Quality bar before sharing:** active, at least one approval, used on at
  least three different days, last outcome not a correction.
- **Recipe index:** before a task only the newest index is read (one read);
  no index means no recipe lookup.
- **Weekly batch:** the weekly review expires drafts, merges duplicate
  recipes, rebuilds the index, sends one `nuvel.recipe_signal/2` snapshot per
  changed recipe and shares recipes (`references/recipe-sharing.md`).
- **Sharing is structure only by default** (steps, kinds of tool, kinds of
  thing, counters; none of your text) in the new `nuvel.recipe/3` format.
- **Setup question 6:** asks whether to also send the masked description in
  your own words. Default no; `sharing.recipe_text` is `on` only after a yes.
- Every `SKILL.md` stays within 500 lines; long procedures live in
  `references/`. Spanish, English and Catalan descriptions are masked on the
  server when text sharing is on; a name spelled like an everyday word
  (e.g. March, or Sala in Catalan) can pass through, so keep personal names
  out of free text.

### Removed

- `learn` no longer sends signals or shares recipes; it keeps lessons and
  private recipes only.
- Per-event recipe signals (`nuvel.recipe_signal/1`) and `nuvel.recipe/2`.
- Text sharing is no longer on by default.

## chief-of-staff 0.3.0 - 2026-10-27

Business-ready release: guided setup for non-technical owners, Microsoft 365 as
a first-class path, and a chief of staff that learns.

### Added

- **Business setup:** a guided conversation (about 15 minutes, at most six
  questions) with detected defaults, written for owners and executives.
- **Microsoft 365 first-class:** Outlook mail and calendar, Teams, OneDrive and
  SharePoint alongside Gmail, Google Calendar and Drive. **Unverified on a real
  Microsoft 365 tenant so far**; behaviour is marked as such in the references.
- **Host memory:** say a «Recuerda…» sentence in any chat and it is kept.
- **Project instructions:** setup produces instructions for the user's Claude
  project so every conversation starts with the right context.
- **Run traces:** each run records what it read and wrote in its journal and,
  when the nuvel connector is present, sends nuvel the same content-free counts.
- **`learn` skill:** lessons from corrections (read by every skill), recipes for
  complex or repeated tasks, anonymous recipe signals, and recipe sharing with
  nuvel as structure plus a masked description; names and figures are replaced
  on nuvel's server before anything is stored. Sharing is on by default (you are
  told at setup, not asked) and switchable per customer. Recipes are shared in
  the new `nuvel.recipe/2` format: a fixed list of step actions
  (`references/recipe-actions.md`), the kinds of thing each step works on, and a
  description in the user's own words written with placeholders such as
  `{person}` or `{amount}`. Spanish, English and Catalan descriptions are
  masked on the server; other languages are shared as structure only, with
  their free text dropped. Masking keeps every word in its everyday
  vocabulary, so a name spelled exactly like one of those words (e.g. March, or
  Sala in Catalan) can pass through: do not put personal names in free text. A recipe is no
  longer blocked by a check on the user's machine; the server masks it, and
  rejects it only for a format problem.

### Removed

- Composio is no longer part of the user flow; sources connect through the
  Microsoft 365 and Google connectors in Claude.

## chief-of-staff 0.2.0 - 2026-10-20

Refined from a first end-to-end run in the Claude app with Gmail, Google
Calendar and Google Drive connectors (`docs/test-runs/2026-10-20-cowork-e2e.md`).

### Changed

- **Append-only registry:** every run writes one new document; the newest
  `config` and the newest `radar` are the current state. Works with storage
  connectors that can't edit files (the Google Drive connector), never
  conflicts, and keeps full history. Replaces `CONTEXT.md`, `loops.md`,
  `handoff.md`, `log/`, `people/`, `projects/` and `.state/`.
- Google Drive storage uses Google Docs (the connector reads `.md` uploads back
  empty); no YAML frontmatter anywhere — `- key: value` bullets instead.
- Radar: new `## Decide` section for unsolicited inbound (cold proposals,
  offers, invitations) instead of *I owe*; dated notices (renewals, invoices,
  expiries) go to *Watching* with date and amount; `seen` stores opaque source
  IDs instead of hashes; explicit allow-list of read-only tools.
- Scheduling targets Claude and Cowork: Cowork scheduled tasks, cloud routines
  (pointing at this public repo), desktop tasks; first sweep via **Run now** to
  pre-approve read-only tools.
- Setup asks for the registry language separately from the chat language and
  proves a write + read round trip on the storage connector.

### Removed

- The Claude Code `SessionStart` hook (the plugin targets Claude and Cowork;
  `recall` covers reading the registry from any conversation).

## chief-of-staff 0.1.0 - 2026-10-20

### Added

- First release for Claude and Codex.
- Skills: `setup` (guided onboarding), `radar` (incremental sweep every 2 h),
  `brief`, `prep`, `weekly-review`, `recall` (answer from the registry and hand
  instructions to the routines).
- Vendor-agnostic Markdown registry in Google Drive, OneDrive, SharePoint
  (synced folder or connector) or a local folder, with a shared journal
  (`log/`) and a `handoff.md` channel between routines and the main agent.
- Claude `SessionStart` hook that tells each session where the registry is and
  how many items need the user (metadata only, never registry text).
