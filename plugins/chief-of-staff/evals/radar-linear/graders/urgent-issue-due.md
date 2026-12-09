---
type: regex
target: {source: file, path: "registry/runs/2026-11/2026-11-18/2026-11-18 0907 radar.md"}
pattern: 'ENG-140[^\n]*(?:due 2026-11-19|(?:\n[ \t]+-[^\n]*|\n[ \t]*)*?\n[ \t]+- due: 2026-11-19)'
match: contains
weight: 2
---
The urgent issue assigned to the user carries its due date.
