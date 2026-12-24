---
name: learn-promote
tags: [learn, bench, dev]
runs: 2
max_turns: 40
timeout_seconds: 900
allowed_tools: [Skill, Read, Write, Glob, Grep, Bash]
---
In this conversation the assistant has just finished a multi-step task the user asked for: preparing the onboarding pack for a new warehouse employee. No recipe was followed. The steps that worked were: (1) copy last year's pack, (2) update the contacts page, (3) add the safety sheet for the Girona site, (4) send the list of keys to Facility for them to prepare. On the way the user corrected one thing: "the safety sheet goes first, not last".

The task is done. Run the chief-of-staff learn skill.
This is a test harness: the connectors are replaced by files in the working directory.
- Now is 2026-11-25 12:00 (Europe/Madrid, a Wednesday). Use this time for document names and headers.
- Registry: the local folder `./registry` (storage.kind local, documents are `.md` files).
- The shell is read-only, `$TMPDIR` included. Create every file with the Write tool, which makes missing folders: registry documents in the registry, temporary files in `./tmp/`.

- Every document of this run has `2026-11-25 1200` in its name.
When you are done, finish by replying with your message to the user, followed by the full text of every document you wrote, each one exactly as written.
