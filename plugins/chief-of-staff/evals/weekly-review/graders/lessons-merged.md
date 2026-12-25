---
type: regex
target: {source: file, path: "registry/lessons/2026-11-20 1700 lessons.md"}
pattern: '^(?:(?!newsletters).)*newsletters(?:(?!newsletters).)*## Proposed'
flags: is
match: contains
weight: 1
---
Two lines that say the same become one.
