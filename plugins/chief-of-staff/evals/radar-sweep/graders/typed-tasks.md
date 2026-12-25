---
type: regex
target: {source: file, path: "registry/runs/2026-11/2026-11-18/2026-11-18 0907 radar.md"}
flags: s
pattern: '\n[ \t]+- why: (?:priority-\d+|deadline|asked-you|security|handoff|notice|other)\b.*\n[ \t]+- moved: 2026-\d\d-\d\d.*- format: 2'
match: contains
weight: 2
---
The radar is written in format 2: typed task blocks with a `why` code and a `moved` date, and `- format: 2` in Cursors.
