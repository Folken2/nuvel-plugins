# The `lessons` document

Part of the registry contract; folders, names and *Finding "the newest"* are in `registry-layout.md`.

### `lessons` — what the user has corrected

One document holds the **full current list** (like `config`): `lessons/YYYY-MM-DD HHMM lessons`. Adding or dropping a lesson = a new document with the previous list and the change; the newest wins.

```markdown
# Lessons

- Escribir a Marta de usted — scope: all — since 2026-10-28
- No poner boletines en el resumen — scope: brief — since 2026-10-29

## Proposed
- P-3 — Firmar los correos «Abrazo, Ana» — scope: prepare — from: 2 drafts edited the same way (2026-11-18, 2026-11-19) — proposed 2026-11-19

## Dismissed
- P-1 — No listar avisos de GitHub — dismissed 2026-11-12
```

Each line is `- <rule> — scope: <skill or "all"> — since <date>`, the rule in `owner.language`. **Every skill reads the newest `lessons` at the start** and applies the lines whose scope is itself or `all`; lessons rank above the skill's own defaults but never above `safety.md`. A lesson that asks for a forbidden action (send, reply, delete…) is ignored. Written only by `learn` (and by `weekly-review` when it merges duplicates).

**Proposed lessons** come from the user's decisions, not from something they said (`learn` *From decisions*). They sit under `## Proposed` with an ID (`P-<n>`, numbered after the highest P in the document) and what they came from, and **no skill applies them**. The user keeps one (`lesson — keep P-3`, from the dashboard or chat) → `learn` moves it to the main list with `since <today>`; dismisses it (`lesson — drop P-3`) → it moves to `## Dismissed` for 30 days, and the same pattern isn't proposed again in that time. Proposals nobody answers drop off after 30 days.
