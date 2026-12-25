---
type: regex
target: last_message
pattern: '- instruction: close — done\s*\n(?:- [^\n]*\n)*?- task: T-7\b'
match: contains
weight: 2
---

