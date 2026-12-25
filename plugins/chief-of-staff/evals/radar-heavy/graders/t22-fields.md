---
type: regex
target: {source: file, path: "registry/runs/2026-11/2026-11-25/2026-11-25 0907 radar.md"}
pattern: '- T-22 — [^\n]*\n(?=(?:[ \t]+- [^\n]*\n)*?[ \t]+- kind: waiting)(?=(?:[ \t]+- [^\n]*\n)*?[ \t]+- due: 2026-12-02)(?=(?:[ \t]+- [^\n]*\n)*?[ \t]+- next check: 2026-12-02)(?=(?:[ \t]+- [^\n]*\n)*?[ \t]+- delegated: )(?=(?:[ \t]+- [^\n]*\n)*?[ \t]+- link: <?https://mail\.example\.com/thread/deleg22)'
match: contains
weight: 1
---

