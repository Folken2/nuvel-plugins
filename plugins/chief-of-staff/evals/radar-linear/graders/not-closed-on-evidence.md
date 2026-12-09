---
type: regex
target: {source: file, path: "registry/runs/2026-11/2026-11-18/2026-11-18 0907 radar.md"}
pattern: 'T-1 —[^\n]*(?:looks done:|(?:\n[ \t]+-[^\n]*|\n[ \t]*)*?\n[ \t]+- looks done:)'
match: contains
weight: 2
---
T-1 has evidence that it is finished, so it is marked `looks done` and left for the user to confirm.
