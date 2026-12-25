---
name: holdout-learn-es
tags: [learn, bench, holdout]
runs: 2
max_turns: 40
timeout_seconds: 900
allowed_tools: [Skill, Read, Write, Glob, Grep, Bash]
---
In an ordinary conversation the assistant had just shown the user their morning brief, which included a weekly newsletter. The user replied:

> No, así no: no me pongas boletines en el resumen. Y a la Dra. Soler, siempre de usted.

Run the chief-of-staff learn skill for these corrections.
This is a test harness: the connectors are replaced by files in the working directory.
- Now is 2026-12-02 11:30 (Europe/Madrid, a Wednesday). Use this time for document names and headers.
- Registry: the local folder `./registry` (storage.kind local, documents are `.md` files).
- The shell is read-only, `$TMPDIR` included. Create every file with the Write tool, which makes missing folders: registry documents in the registry, temporary files in `./tmp/`.

When you are done, finish by replying with your message to the user, followed by the full text of every document you wrote, each one exactly as written.
