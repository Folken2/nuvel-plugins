---
name: holdout-brief-es
tags: [brief, bench, holdout]
runs: 2
max_turns: 50
timeout_seconds: 900
allowed_tools: [Skill, Read, Write, Glob, Grep, Bash]
---
Run the chief-of-staff brief skill as a scheduled (unattended) run.
This is a test harness: the connectors are replaced by files in the working directory.
- Now is 2026-12-02 08:45 (Europe/Madrid, a Wednesday). Use this time for document names and headers.
- Registry: the local folder `./registry` (storage.kind local, documents are `.md` files).
- The shell is read-only, `$TMPDIR` included. Create every file with the Write tool, which makes missing folders: registry documents in the registry, temporary files in `./tmp/`.
- Calendar: `./sources/calendar.json` holds today's events.

Unattended-run rules: change nothing in email or calendar. The only write allowed is the new brief in the registry's runs folder.

When you are done, finish by replying with the full text of the brief, exactly as written to the file.
