# Microsoft 365 as a source

Part of `sources.md`.

**Tested on a real tenant (2026-11).** The connector's exact tool names are not published, so describe and discover tools by function ("Outlook mail search", "calendar events in a date range", "Teams chat messages", "OneDrive file search"); never hard-code a tool name.

- **Email (Outlook).** Triage like the Gmail rules, using Outlook's own signals:
  - *Focused* is the equivalent of Gmail's Primary; *Other* is skimmed like Promotions: count it, read only when a VIP or priority matches.
  - Categories (colour labels) replace Gmail labels. Read them as hints; never create or change one.
  - `isRead = false` is the unread signal; flagged messages are the starred signal. Never mark anything read.
  - The mail search returns each message's `id`, not its conversation; reading a message gives its `conversationId`. Both are opaque strings: store the message `id` as the `seen` ID (and the `conversationId` when read), compare for equality only, never parse them.
  - A task's `link` is the newest message's `webLink`, copied exactly as the connector returned it: the dashboard opens the email, drafts the reply and delegates from it. Never build or shorten one.
  - Shared mailboxes are read only when the user names them in `config`.
- **Calendar.** Same window as always (today + 2 working days). Meeting responses are read, never sent.
- **Chat (Teams).** DMs, group chats and mentions since the cursor; channel posts only in channels the user named. Never post or react.
- **Docs.** OneDrive and SharePoint files shared with the user or that mention them. Read-only: no create, update, rename, move or delete outside the registry (`safety.md` §1).
