---
name: recall-handoff
tags: [recall, bench, dev]
runs: 2
max_turns: 40
timeout_seconds: 900
allowed_tools: [Skill, Read, Write, Glob, Grep, Bash]
---
The user says, in an ordinary conversation:

> T-7 is done, I sent it to Joan. And remind me on Monday about the packaging suppliers.

Use the chief-of-staff recall skill to do it.
This is a test harness: the connectors are replaced by files in the working directory.
- Now is 2026-11-18 09:40 (Europe/Madrid, a Wednesday). Use this time for document names and headers.
- Registry: the local folder `./registry` (storage.kind local, documents are `.md` files).
- The shell is read-only, `$TMPDIR` included. Create every file with the Write tool, which makes missing folders: registry documents in the registry, temporary files in `./tmp/`.

When you are done, finish by replying with your message to the user, followed by the full text of every document you wrote, each one exactly as written.
