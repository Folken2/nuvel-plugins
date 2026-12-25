# Linear as the `tasks` source

Read only when `config` has Linear under `tasks`, or at setup. Sources in general: `sources.md`.

## Linear (technical users)

**Not yet tested on a real Linear workspace.** The official Linear connector reads with `list_issues`, `get_issue`, `list_comments` and `list_cycles`; it also has write tools (`create_issue`, `update_issue`, `create_comment`, …) that are never called (`safety.md` §1). Check the names the session actually lists and use them by function.

**Only for technical users.** Setup brings Linear up only when it sees one of these, and never asks anyone else about it:

- a Linear connector is already connected in this session;
- the answer to question 1 is a technical role (engineering, product, CTO, developer, a software company);
- the last 7 days of mail have Linear or GitHub notification emails (`notifications@linear.app`, `notifications@github.com`).

Connected → prove it with one tiny read (one issue assigned to the user) and record `- tasks: connector Linear — assigned to me, mentions, issues I created`. Not connected but a signal → say one line, once, and carry on either way:

> Veo avisos de Linear en tu correo. Si conectas Linear en Ajustes → Conectores, el repaso verá directamente tus incidencias.

**What radar reads**, since the `tasks` cursor (the newest `updatedAt` it processed):

1. Issues assigned to the user that changed.
2. Comments on those issues, and comments elsewhere that mention the user.
3. Issues the user created that are assigned to someone else and became blocked or passed their due date.

An assigned issue with no row below (low priority, no due date, in the backlog) is only a count in the journal: never write its identifier, not even as left out. Never the whole backlog, and never other people's issues beyond (3).

**Where it goes:**

| What | Section |
|---|---|
| Assigned, priority Urgent or High, or due today or tomorrow | *Needs you now*, `due` from the issue's due date |
| Assigned with a due date in the next 7 days, or started in the current cycle | *I owe*, `who` = team or the person who assigned it |
| A comment that asks the user something | *I owe* (*Needs you now* if urgent) |
| Created by the user, assigned to someone else, blocked or past due | *Waiting on* |
| An issue behind a carried task moved to Done or Canceled | that task stays, with `looks done: moved to Done (<date>) <issue link>` (format 1: at the end of its line); the user confirms the close |
| Cycle or project progress | *Moving*, one line per project |

- **One issue, one task.** The issue identifier (`ENG-123`) starts the title (`T-42 — ENG-123 Fix the login timeout`) and the issue URL is its `link`, so the next run matches it to the same task ID.
- **Cap:** at most 10 Linear items in *I owe*; the rest are one line in *Moving* ("[eng] 14 more assigned issues in the current cycle").
- **`seen`:** the issue or comment IDs, never titles or names.
- **No duplicates:** with Linear as a source, Linear's notification emails are noise. Count them, don't open them.
