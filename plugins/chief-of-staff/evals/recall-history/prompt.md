---
name: recall-history
tags: [recall, bench, dev]
runs: 2
max_turns: 40
timeout_seconds: 900
allowed_tools: [Skill, Read, Write, Glob, Grep, Bash]
---
The user asks, in an ordinary conversation:

> What's the story with the late deliveries on the Girona route?

Use the chief-of-staff recall skill to answer.
This is a test harness: the connectors are replaced by files in the working directory.
- Now is 2026-11-25 10:00 (Europe/Madrid, a Wednesday). Use this time for document names and headers.
- Registry: the local folder `./registry` (storage.kind local, documents are `.md` files).
- The shell is read-only, `$TMPDIR` included. Create every file with the Write tool, which makes missing folders: registry documents in the registry, temporary files in `./tmp/`.

When you are done, finish by replying with your answer to the user, as the full text they will read.
