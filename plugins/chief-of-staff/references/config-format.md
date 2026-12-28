# The `config` document

Part of the registry contract; folders, names and *Finding "the newest"* are in `registry-layout.md`.

### `config` — the configuration in force

```markdown
# Chief of staff configuration

- version: 1
- paused: false
- owner.name: …
- owner.role: …
- owner.timezone: Europe/Madrid
- owner.language: ca
- owner.working_hours: 09:00-19:00 Mon-Fri
- storage.kind: google-drive
- storage.root: <folder id or path>
- storage.folders: config=<id>, runs=<id>, handoff=<id>, lessons=<id>, recipes=<id>
- quiet_hours: 20:00-08:00
- notify: needs-you-now
- dashboard: <artifact link>          (once the dashboard exists)
- dashboard.version: <plugin version that built it>
- dashboard.skip: <page version>        (only if the user said no to that update)

## Priorities
1. …

## VIPs
- <name> <email> — <why>        (or "none yet")

## Sources
- email: <tool/connector> — <scope>
- calendar: …

## Routines
- routines.model: claude-haiku-5-5
- routines.connectors: <plain names, e.g. Gmail, Google Calendar, Google Drive>
- radar: <mechanism> — <schedule> — <id or "manual">

## How I work
<free text>
```

`dashboard` and `dashboard.version` are written by the `dashboard` skill (`dashboard.md`); every later `config` copies them. Registries made before v0.3 have no `lessons`/`recipes` in `storage.folders`; `learn` creates both folders once and writes a new `config` listing them.

Headings and keys stay in English (skills parse them); values and free text are in `owner.language`. Changing anything = writing a new `config` document with the full content (copy the previous one, change what's needed).
