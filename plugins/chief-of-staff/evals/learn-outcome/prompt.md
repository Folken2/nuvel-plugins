---
name: learn-outcome
tags: [learn, bench, dev]
runs: 2
max_turns: 40
timeout_seconds: 900
allowed_tools: [Skill, Read, Write, Glob, Grep, Bash]
---
Earlier in this same conversation (at 10:05) the assistant prepared the monthly sales report by following the recipe `monthly-report`, and the learn skill already recorded that use. The user has just read the report and replied:

> Perfect, exactly what I wanted.

Run the chief-of-staff learn skill for this reaction.
This is a test harness: the connectors are replaced by files in the working directory.
- Now is 2026-11-25 10:20 (Europe/Madrid, a Wednesday). Use this time for document names and headers.
- Registry: the local folder `./registry` (storage.kind local, documents are `.md` files).
- The shell is read-only, `$TMPDIR` included. Create every file with the Write tool, which makes missing folders: registry documents in the registry, temporary files in `./tmp/`.

- Every document of this run has `2026-11-25 1020` in its name.
When you are done, finish by replying with your message to the user, followed by the full text of every document you wrote, each one exactly as written.
