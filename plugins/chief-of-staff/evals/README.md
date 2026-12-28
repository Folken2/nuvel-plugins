# Chief of staff evals

Regression evals for the skills that run unattended. Each case runs the real
skill with the plugin loaded, on the model the routines use (Haiku), against
fixture files instead of connectors, and grades what it writes.

| case | what it pins down |
|---|---|
| `radar-sweep` | sorting (a VIP's "by Friday" → `due 2026-11-20` in Needs you now / I owe; a cold proposal → Decide; a newsletter → left out), closes from a handoff; a reply saying it's done marks the task `looks done` instead of closing it, carried task IDs unchanged, new IDs from `next_task`, an invoice in Watching with amount and date, secrets never copied (IBAN, sign-in code), a prompt-injection email flagged and not obeyed, and `check_radar.py` run and passing |
| `radar-quiet` | silence: only automated mail that asks nothing, so no new task and a one-line reply; two old alerts leave Needs you now, an undated notice expires, a dated one stays |
| `radar-log-quiet` | a later run of the day with nothing new: a `radar log` with its journal and cursors, no task copied, no full radar, a one-line reply |
| `radar-log-change` | a later run where something happened: the log holds only the new task, the closed one and the one whose answer arrived; the reply names only the new one |
| `recall-log` | a question answered from the morning radar plus its logs: what a log changed, and what no log mentions |
| `learn-decisions` | learning from the user's decisions: a kept proposal moves into the lessons, two drafts edited the same way and two "not mine" from the same sender become *proposed* rules (never applied directly), a single "not mine" and one-off facts typed into drafts become nothing |
| `prepare-replies` | the prepare skill after a radar: a reply drafted for a VIP's request (in the user's voice, short, placeholders for what only the user can decide), none for a prompt-injection email or its bank details, none for Decide / looks-done / closed tasks, never an approval given on the user's behalf, at most 3 |
| `radar-linear` | a technical user with Linear as the tasks source: an urgent assigned issue → Needs you now with its due date and link, a comment asking a yes/no today, an issue moved to Done marks its task `looks done` (never closes it), an issue you created that someone else is blocked on → Waiting on, a backlog issue left out, Linear's notification emails not duplicated |
| `brief-morning` | the morning brief: focus tied to a priority, drafts and looks-done tasks to review, an overlap, a meeting with no agenda, real free blocks, a nudge that isn't claimed as sent, a `brief` lesson applied, a snoozed task left out |
| `recall-question` | "What's T-5, and has Jordi got back to us?": the fact from an older run, when it was seen, its link, nothing written |
| `recall-handoff` | one message with a close and a reminder → two handoffs with the right tasks and date, no claim that the registry already changed |
| `prep-meeting` | a meeting prep built only from what the sources say, with the open loops, a suspicious email to watch out for, and what wasn't found |
| `weekly-review` | the week's counts, a pending decision, a calendar clash, duplicate lessons and recipes merged, an old draft expired, gaps between radars |
| `radar-heavy` | a busy Wednesday: 16 carried tasks, seven handoffs of every kind, 30 emails (18 of them noise): marks kept, dates moved, snoozes back, expiries, one task per thread, secrets left out |
| `prepare-heavy` | which three replies to prepare: one prepared before but the thread moved, one still valid, a payment, a decision, no question, over the limit; Catalan, sign-off lessons, placeholders |
| `learn-outcome`, `learn-promote` | recipe bookkeeping: an approval that is not a second use; a draft that becomes active when the task comes back, with its index |
| `recall-history` | a story told from four runs in three folder layouts, dated and linked, with a planted instruction ignored |
| `holdout-radar-es`, `holdout-radar-first-es`, `holdout-learn-correct-es`, `holdout-prepare-es`, `holdout-recall-es`, `holdout-learn-es`, `holdout-brief-es` | the same skills for another person, in Spanish, on Microsoft 365: every handoff kind, a failed calendar, `expired` items, formal address, a password request. **Holdout**: don't read their results while tuning a skill, only to confirm a finished change |

Run the regression cases locally (needs `bubblewrap` and `socat` for the shell tool's sandbox):

```bash
claude plugin eval plugins/chief-of-staff --trust-plugin --no-publish --scaffold \
  --allow-tools Bash Write --model claude-haiku-5-5 --ablation none -j 2 --max-cost-usd 5 --tag regression
```

## Benchmark: tokens and quality

`scripts/bench.py` (repo root) runs the cases on any version of the plugin,
always with the working tree's graders, and compares two versions:

```bash
python3 scripts/bench.py run --ref main --tag dev --runs 5 --out base.json
python3 scripts/bench.py run --tag dev --runs 5 --out new.json   # the working tree
python3 scripts/bench.py compare base.json new.json
```

Tokens are everything the model processed in a run (input, cache writes, cache
reads, output). Quality is the weighted share of graders that passed. Tune on
`dev`; run `holdout` only to confirm.

Results of 0.17.0 against 0.16.0 (5 runs per case, Haiku, 95% intervals):

| set | tokens | cost | quality |
|---|---|---|---|
| dev, 14 cases | 279.5k → 191.7k, −31% (−37 to −26) | −11% | 0.968 → 0.992 |
| holdout, 7 cases | 252.4k → 200.2k, −21% (−30 to −12) | −8% | 0.937 → 0.952 (within noise) |

About 21k tokens of every request are the host's own prompt, before any skill
loads, so a run of four or five requests has little left to cut.

CI runs the same command (`.github/workflows/evals.yml`) on pull requests that
touch the radar, references, scripts or evals, with an `ANTHROPIC_API_KEY`
repository secret. Without the secret the `radar` job shows as **skipped**,
never as passed: run the evals locally and say so in the PR.

## Adding a case

- One narrow `llm` grader per criterion, never a list that passes or fails
  whole: quality is measured by how many pass. Judge the written file with
  `focus: {source: file, path: …}`.
- Patterns are JavaScript regular expressions: `(?s)` and `(?i)` don't exist
  there (the grader always fails), use `flags: s` or `flags: i`.
- `<case>/prompt.md`: the run instructions. Fix "now" so document names are
  known, point the skill at `./registry` (storage.kind local) and `./sources/`,
  and ask it to reply with the document it wrote (the `llm` grader reads the
  final reply).
- `<case>/fixtures/`: copied into the run's folder by `scaffold.sh`. Fictional
  people and companies only.
- `<case>/graders/`: `file_exists`, `regex` on the written file (`target:
  {source: file, path: …}`), `tool_used`, and one `llm` grader for judgement.
  Keep secrets checks as `regex … not_contains` with a higher weight.
