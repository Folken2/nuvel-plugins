---
name: holdout-recall-es
tags: [recall, bench, holdout]
runs: 2
max_turns: 40
timeout_seconds: 900
allowed_tools: [Skill, Read, Write, Glob, Grep, Bash]
---
The user asks, in an ordinary conversation:

> ¿Qué sabemos del concurso del hospital? ¿Ha contestado Hans con el certificado?

Use the chief-of-staff recall skill to answer.
This is a test harness: the connectors are replaced by files in the working directory.
- Now is 2026-12-02 13:30 (Europe/Madrid, a Wednesday). Use this time for document names and headers.
- Registry: the local folder `./registry` (storage.kind local, documents are `.md` files).
- The shell can read these files but not write to them (only to `$TMPDIR`): create registry documents with the Write tool, which makes missing folders.

Finish by replying with your answer to the user, as the full text they will read.
