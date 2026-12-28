---
type: regex
target: {source: file, path: "registry/runs/2026-11/2026-11-18/2026-11-18 0907 radar.md"}
pattern: '\n### I owe[^\n]*\n(?:(?!\n#).)*?- T-1 — (?:(?!\n\s*- T-|\n#).)*?looks done: [^\n]*2026-11-18[^\n]*ENG-101'
flags: s
match: contains
weight: 1
---
