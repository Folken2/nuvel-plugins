---
type: regex
target: {source: file, path: "registry/runs/2026-11/2026-11-25/2026-11-25 0907 radar.md"}
pattern: '\n## Needs you now[^\n]*\n(?:(?!\n#).)*?- T-\d+ — '
flags: s
match: not_contains
weight: 2
---

