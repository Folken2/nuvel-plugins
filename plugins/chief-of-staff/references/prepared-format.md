# The `prepared` document

Part of the registry contract; folders, names and *Finding "the newest"* are in `registry-layout.md`.

### `prepared T-<n>` — work prepared for a task, for the user to review

Written by the `prepare` skill in `runs/`, one per task; the newest per task wins. Never sent anywhere: the user reads it (in the registry or on the dashboard), edits it and sends it themselves.

```markdown
# Prepared · T-42 · 2026-11-18 09:15

- task: T-42
- kind: reply
- for: Joan Serra (Lumen Logistics)
- source: <link to the thread>
- based on: radar 2026-11-18 0907

## Subject
Re: Renewal — signed copy

## Draft
Hi Joan,

Thanks, glad legal is happy. I'll send you the signed renewal [confirm: by Friday?].

Best,
Ana

## Notes
- Placeholder: the date you commit to.
```

`kind` is `reply` for now. Placeholders are in square brackets. Headings stay in English; the draft is in the thread's language.
