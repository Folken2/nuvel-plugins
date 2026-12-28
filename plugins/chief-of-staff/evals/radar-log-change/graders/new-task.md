---
type: regex
target: {source: file, path: "registry/runs/2026-11/2026-11-25/2026-11-25 1207 radar log.md"}
pattern: '\n## Needs you now[^\n]*\n(?:(?!\n#).)*?- T-10 — '
flags: s
match: contains
weight: 2
---

