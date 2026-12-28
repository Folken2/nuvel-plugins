---
type: regex
target: {source: file, path: "registry/runs/2026-11/2026-11-25/2026-11-25 1207 radar log.md"}
pattern: '\n##+ Closed[^\n]*\n(?:(?!\n#).)*?- T-6 — [^\n]*done'
flags: s
match: contains
weight: 2
---

