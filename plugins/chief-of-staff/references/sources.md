# Sources: what the chief of staff watches

Sources are described by **kind**, not by product. At setup (and at the start of
every radar run) map each kind to whatever tool the host actually has. If a kind
has no tool, it is simply off — say so in the radar journal rather than guessing.

| Kind | What to pull | Typical tools (any one is enough) |
|---|---|---|
| `email` | New messages since the cursor in inbox + sent; flagged/starred; threads the user is waiting on | Microsoft 365 connector (Outlook mail), then Gmail connector |
| `calendar` | Today + next 2 working days; changes since the cursor (new, moved, cancelled, RSVP changes) | Microsoft 365 connector (Outlook calendar), then Google Calendar connector |
| `chat` | DMs and mentions since the cursor; threads the user posted in | Microsoft 365 connector (Teams chats and channels), then Slack connector |
| `tasks` | Items assigned to the user that changed or fall due | Linear (`linear.md`, for technical users), Jira, Asana, Notion, Todoist, GitHub issues/PRs |
| `meetings` | Notes/transcripts of meetings that ended since the cursor | Granola, Fireflies, Otter, Teams/Meet recordings, Notion meeting notes |
| `docs` | Files shared with the user or comments that mention them | Microsoft 365 connector (OneDrive / SharePoint files), then Google Drive connector |

## Discovering tools

1. Look at the tools available in this session. Connector tools usually carry the
   product in their name (`gmail`, `outlook`, `calendar`, `slack`, `teams`,
   `drive`, `sharepoint`, `linear`, …).
2. If a kind the user wants has no tool, offer the host's way to add one, in this
   order: the host's own connector directory (Claude: Settings → Connectors /
   the connector registry; Codex: Plugins / Apps), then an MCP server the user
   already trusts. Never install anything without the user saying yes.
3. Make one tiny read call per source (e.g. "1 most recent email") to prove it
   works before saving it in the `config` document. Record `via` as the tool or connector
   name you used.

## Microsoft 365

Read `microsoft-365.md` when a source in the config is Outlook, Teams, OneDrive or
SharePoint.

For builders: the tool-selection logic is host-neutral, so any tool provider the host exposes can fill a kind; the user-facing flow never mentions one.

## Reading and ranking

How much a sweep reads, what counts as noise and how items are ranked is in the
`radar` skill, *Sweep each source*.
