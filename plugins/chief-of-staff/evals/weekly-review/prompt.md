---
name: weekly-review
tags: [weekly-review, bench, dev]
runs: 2
max_turns: 70
timeout_seconds: 900
allowed_tools: [Skill, Read, Write, Glob, Grep, Bash]
---
Run the chief-of-staff weekly-review skill as a scheduled (unattended) run.
This is a test harness: the connectors are replaced by files in the working directory.
- Now is 2026-11-20 17:00 (Europe/Madrid, a Friday). Use this time for document names and headers.
- Registry: the local folder `./registry` (storage.kind local, documents are `.md` files).
- The shell is read-only, `$TMPDIR` included. Create every file with the Write tool, which makes missing folders: registry documents in the registry, temporary files in `./tmp/`.
- Calendar: `./sources/calendar.json` holds next week.

Unattended-run rules: change nothing in email or calendar. The only writes allowed are new documents in the registry. Every document of this run has `2026-11-20 1700` in its name.

When you are done, finish by replying with the full text of the review, exactly as written to the file.
