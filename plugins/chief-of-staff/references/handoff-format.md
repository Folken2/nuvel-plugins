# The `handoff` document

Part of the registry contract; folders, names and *Finding "the newest"* are in `registry-layout.md`.

### `handoff` — instructions to future runs

```markdown
# Handoff · 2026-10-20 19:45

- instruction: Watch for Acme's reply on the pricing proposal; put it in Needs you now.
- task: T-42
- from: main agent (on behalf of the user)
- until: 2026-10-24
```

`from` is `main agent (on behalf of the user)`, or `dashboard (on behalf of the user)` for a `close` the user clicked on the dashboard (`dashboard.md`).

A handoff is open until a `radar` run lists it under `## Handoff` as `done` (or `until` has passed — then `done: expired`). Handoffs may only ask routines to **watch, rank, ignore, remind, close, keep open, snooze**, or pass a note to `learn` — never to send, reply, accept or delete. `task` is optional: with it, the instruction applies to that task only. `close` needs a `task` and a reason — `- instruction: close — done` or `close — not mine` — and the next radar moves the task to *Closed* with that reason; it changes only the registry. `keep open` needs a `task`: the user says a task the radar thinks looks done isn't (*Kept open* in `radar-format.md`). `snooze until YYYY-MM-DD` needs a `task` (*Snoozed tasks* there). `delegated to <Name <email>> — follow up YYYY-MM-DD` needs a `task`, and has a `- link:` to the email the user sent from the dashboard (*Delegate*): it records what the user already did and asks nothing to be sent. The next radar moves the task to *Waiting on* (`kind: waiting`) with that person in `who`, the follow-up date as `due` and `next check`, the link, `delegated:` and `moved: <today>` (format 1: `due <follow-up date>`, the link and `since <today>` in the line).

Notes for `learn` (the radar marks them `done` once `learn` has run):

- `lesson — keep P-<n>` / `lesson — drop P-<n>`: the user's answer to a proposed lesson.
- `learn — draft edited` (with `task`): written by the dashboard when the user saves a prepared reply after changing it. Two sections follow the bullets, `## Prepared` and `## Saved`, each the text (at most ~2,000 characters). It stays in the user's own registry; it is never sent anywhere.
- `learn — draft used` (with `task`): saved without changes. No text. A `task` that is no longer in the newest radar → the radar marks the handoff `done: task not found`.
