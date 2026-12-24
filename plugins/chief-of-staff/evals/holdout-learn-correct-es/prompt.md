---
name: holdout-learn-correct-es
tags: [learn, bench, holdout]
runs: 2
max_turns: 40
timeout_seconds: 900
allowed_tools: [Skill, Read, Write, Glob, Grep, Bash]
---
Earlier in this same conversation (at 17:30) the assistant prepared a tender offer by following the recipe `oferta-concurso`, and the learn skill already recorded that use. The user has just replied:

> Casi. El precio va siempre sin IVA, corrígelo la próxima vez.

Run the chief-of-staff learn skill for this reaction.
This is a test harness: the connectors are replaced by files in the working directory.
- Now is 2026-12-03 18:00 (Europe/Madrid, a Thursday). Use this time for document names and headers.
- Registry: the local folder `./registry` (storage.kind local, documents are `.md` files).
- The shell can read these files but not write to them (only to `$TMPDIR`): create registry documents with the Write tool, which makes missing folders.

- Every document of this run has `2026-12-03 1800` in its name.
When you are done, finish by replying with your message to the user, followed by the full text of every document you wrote, each one exactly as written.
