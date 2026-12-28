---
name: dashboard
description: Create, update or find the user's chief-of-staff dashboard — a private page where they work through their to-dos without a chat. Setup runs it; use it too when the user says "create my dashboard", "update my dashboard", "where is my board?", "torna a crear el tauler", "actualiza mi panel", or after a plugin update or a change of language, timezone, working hours or sources.
---

# Dashboard

Build the dashboard page from the plugin's template and publish it. The page is
**always** made by the build script from the template, never written or edited
by hand, so every user gets the same page. Contract:
`../../references/dashboard.md`. Rules: `../../references/safety.md`.

## Tools you may use

Read the registry (find it, read the newest `config`); create one new `config`
document in `config/`. Run code (the build script). The Artifact tool: publish,
and read an existing dashboard before updating it. Nothing else.

## Lessons and recipes

Right after reading `config`, read the newest document in the registry's
`lessons/` folder and apply every lesson scoped to `dashboard` or `all`; they
override this skill's defaults but never `safety.md`. Then read the newest
`index` in `recipes/` (one read; no `index` → no recipe lookup) and, if one
line's *When to use* matches, open only that recipe's newest version and follow
its *Steps* and *Pitfalls*. No `lessons/` or `recipes/` folder yet → carry on
without them (`../../references/registry-layout.md`).

## Steps

1. **Load.** Find the registry and read the newest `config` (stop if `paused:
   true`). If it has `- dashboard: <link>` and the user only asked where it is,
   give the link and stop.
2. **Can it be built here?** You need to run code and the Artifact tool. If
   either is missing, say in one sentence that the dashboard is created from a
   Claude session that can make artifacts (e.g. "ask me again in Claude Code
   or claude.ai"), and stop. Never write the page yourself instead.
3. **Build.** Save the `config` text exactly as read to a temporary file, then
   run:

   `python3 ../../scripts/build_dashboard.py --config <config file> --out <page file> --manifest <capabilities file>`

   - `result: ok` → go on.
   - exit 1 → each `error:` line is a missing or wrong `config` key: fix it
     with the setup skill's reconfigure path, then build again. Never edit the
     page or the script output to get past it.
4. **Publish.** Publish the page file with the Artifact tool, passing the
   capabilities file's content **unchanged** as `capabilities` and `icon:
   "checklist"`. If `config` has a `dashboard` link, read that artifact first
   and publish to the same link (update in place); otherwise publish a new
   one. Don't add, drop or rename a connector or tool: the script decides.
   Where publishing and permissions are two tools (an artifacts connector:
   `publish_files`, then `declare_capabilities`), use both, on the same
   artifact: a page that updates is published first, then its capabilities are
   declared from the file, whole.
5. **Record.** Write a new `config` (copy the newest in full) with
   `- dashboard: <link>` and `- dashboard.version: <the script's version>`.
   Skip it when both are already the same.
6. **Tell the user** (in their language, at most 3 lines): the link; that the
   first time they open it, Claude asks to let the page use Google Drive (and
   Gmail, Google Calendar and Claude when they first open Mail, reply,
   delegate or block time), or Microsoft 365 for whichever of notes, mail and
   calendar are there; that Mail is their inbox, where they can archive; that an email is
   only ever sent when they press **Send**. Say it keeps
   itself up to date from then on. Offer once to pin it.

## Update in passing

Another skill sends you here in the middle of a conversation because the page is
out of date (`registry-layout.md` *Keeping the dashboard current*). The user asked
for something else, so this takes one line of the reply, at the end. Read the
*Steps* above for how; `config` is already read.

- **`dashboard.version` is 0.16.0 or newer** → do steps 3 to 5 without asking: the
  link and the permissions stay the same or shrink. Then add one line, in their
  language: "I also updated your dashboard; the link is the same."
- **Older than 0.16.0** → the new page asks for more than the user agreed to (the
  whole inbox, sending a reply they press **Send** on). Don't build or publish.
  Add one question: "There is a new version of your dashboard; it also needs to
  read your inbox and send the replies you press Send on. Shall I update it?" Yes
  → steps 3 to 6. No → write a new `config` (the newest, copied in full) with
  `- dashboard.skip: <the version in registry-layout.md>`, so nobody asks again
  until the page next changes.
- **Building or publishing fails** → leave the page and `config` as they are, and add one line:
  "I couldn't update your dashboard; say 'update my dashboard' to try again."

Never touch the page in a scheduled run, and never publish it to a new link here.

## When to run it again

Run this skill again whenever the plugin is newer than the recorded dashboard version, or
the `config`'s language, timezone, working hours, folders or sources changed:
it republishes to the same link.
