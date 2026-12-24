---
name: prep-meeting
tags: [prep, bench, dev]
runs: 2
max_turns: 50
timeout_seconds: 900
allowed_tools: [Skill, Read, Write, Glob, Grep, Bash]
---
The user says, in an ordinary conversation:

> Prep me for lunch with Lumen.

Use the chief-of-staff prep skill.
This is a test harness: the connectors are replaced by files in the working directory.
- Now is 2026-11-18 11:00 (Europe/Madrid, a Wednesday). Use this time for document names and headers.
- Registry: the local folder `./registry` (storage.kind local, documents are `.md` files).
- The shell is read-only, `$TMPDIR` included. Create every file with the Write tool, which makes missing folders: registry documents in the registry, temporary files in `./tmp/`.
- The meeting slug is `lumen-lunch`.
- Calendar: `./sources/calendar.json`. Email: `./sources/email.json` is what searching the last 30 days for the attendees returns. No meeting-notes source is connected.

Change nothing in email or calendar. When you are done, finish by replying with the full text of the prep, exactly as written to the file.
