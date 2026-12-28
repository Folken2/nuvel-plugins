#!/usr/bin/env python3
"""Check a new radar document against the radar contract before it is saved.

    python3 check_radar.py [--previous PREVIOUS [--log LOG ...]] [--config CONFIG] NEW
    python3 check_radar.py --next T-<n> --needs T-<n>,T-<n>|none [--config CONFIG] LOG

Covers what an unattended run is most likely to get wrong: the header line,
the sections and their order, deadlines written as real dates, the cursors,
secrets or long email text copied into the registry, and every task-ID rule
(check_task_ids.py, run on the same two documents). PREVIOUS and NEW are the
text of two radars (Markdown, or what a storage connector reads back from a
Google Doc). NEW can be `-`: the text comes on standard input, with no
temporary file. Leave out --previous on the very first radar. A radar whose
Cursors say `- format: 2` has typed tasks (a task line plus indented `- key:
value` fields) and is held to the format-2 rules; CONFIG (the newest `config`)
lets the check know how many `## Priorities` there are.

NEW can also be a `radar log`: only what this run changed. It is applied to the
picture so far (PREVIOUS plus the earlier --log documents of the day) and the
result is held to the same rules; what was already wrong before this log is not
reported again. When the earlier documents are not files (Google Drive,
OneDrive), don't copy them out: --next (their `next_task`) and --needs (the
tasks in Needs you now, or `none`) are all a log's check needs.

Prints `error: ...` and `warning: ...` lines, then `tasks_new`, `tasks_closed`,
`id_errors`, `notify` (the tasks that entered Needs you now since PREVIOUS:
the only ones a scheduled run tells the user about; `none` = stay silent) and
`result: ok` or `result: failed`. Exit 0 = no errors, 1 =
errors, 2 = bad usage. Standard library only; Python 3.8+. Contract:
references/radar-format.md and references/safety.md.
"""

from __future__ import annotations

import argparse
import datetime as dt
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_task_ids  # noqa: E402  (same folder)
import radar_state  # noqa: E402  (same folder)

MD_ESCAPE_RE = check_task_ids.MD_ESCAPE_RE
HEADER_RE = re.compile(
    r"^#\s*Radar · (\d{4}-\d{2}-\d{2}) (\d{2}:\d{2}) · (scheduled|interactive) · [^—]+? — (ok|partial|error)\s*$"
)
LOG_HEADER_RE = re.compile(HEADER_RE.pattern.replace("Radar ·", "Radar log ·"))
# In this order. Owner is optional (no name in config); Trace only in radars made before 0.16.
SECTIONS = ["Owner", "Journal", "Needs you now", "Decide", "Today", "Open loops", "I owe", "Waiting on",
            "Closed", "Moving", "Watching", "Handoff", "Cursors", "Trace"]
OPTIONAL = {"Owner", "Trace"}
HEADING_RE = re.compile(r"^\s*(#{2,3})\s*([A-Za-z][A-Za-z ]*?)\s*(\(.*\))?\s*$")
BULLET_RE = re.compile(r"^\s*[-*•]\s+(.*)$")
DUE_RE = re.compile(r"\bdue\b\s*(\S*)")
CURSOR_RE = re.compile(r"^(\w[\w ]*?):\s*(.+?)\s+—\s+(ok|error\b.*)$")
ISO_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2})?([+-]\d{2}:\d{2}|Z)$")
SECRET_PATTERNS = [
    ("an IBAN", re.compile(r"\b[A-Z]{2}\d{2}(?:[ ]?[A-Z0-9]{4}){3,7}\b")),
    ("a one-time code", re.compile(r"\b(?:code|codi|código|OTP|PIN|verification)\b[^\n\d]{0,20}\b\d{4,8}\b", re.I)),
    ("a password", re.compile(r"\b(?:password|contrasenya|contraseña)\s*[:=]\s*\S+", re.I)),
    ("an API key or token", re.compile(r"\b(?:sk|pk|rk|ghp|gho|xox[abp])[-_][A-Za-z0-9_-]{16,}\b")),
]
CARD_RE = re.compile(r"\b(?:\d[ -]?){13,19}\b")
LONG_BULLET = 400   # characters: summarise and link instead
MAX_LINES = 150
MAX_LINES_TYPED = 300  # format 2: a few field lines per task
MAX_ASK_WORDS = 25
KINDS = {"Decide": "decide", "I owe": "owe", "Waiting on": "waiting", "Watching": "watching"}
WHY_RE = re.compile(r"^(priority-[1-9]\d*|deadline|asked-you|security|handoff|notice|other)$")
DATE_FIELDS = ("due", "next check", "since", "moved", "kept open", "snoozed until")
MAX_NEEDS = 5
ALERT_WHYS = {"security", "notice", "other"}  # nobody is waiting for an answer and no priority is at stake
ALERT_DAYS = 3    # an undated alert that hasn't moved for longer leaves Needs you now
NOTICE_DAYS = 14  # an undated Watching notice that hasn't moved for this long expires
CLOSE_REASONS = ("done", "not mine", "expired")  # the user's close handoff, or the radar's own `expired`
LOOKS_DONE_RE = re.compile(r"—\s*looks done:\s*(.+)$")
SNOOZED_RE = re.compile(r"—\s*snoozed until\s*(\S+)\s*$")


def luhn(digits: str) -> bool:
    total, alt = 0, False
    for ch in reversed(digits):
        d = int(ch)
        if alt:
            d *= 2
            if d > 9:
                d -= 9
        total += d
        alt = not alt
    return total % 10 == 0


def sections(text: str) -> tuple[list[str], dict[str, list[str]]]:
    """Section order and each section's item bullets. A typed task's field bullets (indented deeper
    than the item above them) are not items: they are read through check_task_ids.parse."""
    order: list[str] = []
    body: dict[str, list[str]] = {}
    for line in text.splitlines():
        m = HEADING_RE.match(line)
        if m and not BULLET_RE.match(line):
            name = m.group(2).strip()
            known = next((s for s in SECTIONS if s.lower() == name.lower()), None)
            if known:
                order.append(known)
                body.setdefault(known, [])
    for sec, item, parent in check_task_ids.walk(text):
        if sec in body and parent is None:
            body[sec].append(item)
    return order, body


def priorities(config: str | None) -> int | None:
    """How many numbered items the config's `## Priorities` has (None: no config given)."""
    if config is None:
        return None
    n, inside = 0, False
    for line in MD_ESCAPE_RE.sub(r"\1", config).splitlines():
        if re.match(r"^\s*#{1,3}\s", line):
            inside = line.strip().lstrip("#").strip().lower() == "priorities"
        elif inside and re.match(r"^\s*(\d+[.)]|[-*•])\s+\S", line):
            n += 1
    return n


def typed(radar: "check_task_ids.Radar", n_priorities: int | None, today: dt.date | None) -> tuple[list[str], list[str]]:
    """Format-2 rules for each open task's fields (references/radar-format.md)."""
    errors: list[str] = []
    warnings: list[str] = []
    for n, where in sorted(radar.tasks.items()):
        sec = where[0][0]
        f = radar.fields.get(n, {})
        if sec == "Closed":
            if "looks done" in f:
                errors.append(f"T-{n} is in Closed and marked `looks done`: a closed task needs no mark")
            continue
        missing = [k for k in ("kind", "why", "since", "moved") if not f.get(k)]
        if missing:
            errors.append(f"T-{n} in {sec} has no {', '.join(missing)} field (format 2: '  - key: value' under the task line)")
        kind, why = f.get("kind", "").lower(), f.get("why", "").lower()
        if kind and kind not in KINDS.values():
            errors.append(f"T-{n}: kind {kind!r} is not one of {', '.join(KINDS.values())}")
        elif kind and sec in KINDS and KINDS[sec] != kind:
            errors.append(f"T-{n} is in {sec} with kind {kind!r}: its section must match its kind (or be Needs you now)")
        if sec == "Needs you now" and kind == "watching":
            errors.append(f"T-{n}: a watching task never goes in Needs you now")
        if why and not WHY_RE.match(why):
            errors.append(f"T-{n}: why {why!r} is not a known code (priority-<n>, deadline, asked-you, security, handoff, notice, other)"
                          + ("; a VIP is not a reason: write the task's real why" if why == "vip" else ""))
        pm = re.match(r"^priority-(\d+)$", why)
        if pm and n_priorities is not None and int(pm.group(1)) > n_priorities:
            errors.append(f"T-{n}: {why} but config has {n_priorities} priorities")
        dates = {}
        for key in DATE_FIELDS:
            if key in f:
                val = f[key].split()[0].rstrip(".,;") if f[key].split() else ""
                try:
                    dates[key] = dt.date.fromisoformat(val)
                except ValueError:
                    errors.append(f"T-{n}: `{key}:` must be a date YYYY-MM-DD, got {f[key][:20]!r}")
        if "since" in dates and "moved" in dates and dates["moved"] < dates["since"]:
            errors.append(f"T-{n}: moved {dates['moved']} is before since {dates['since']}")
        idle = (today - dates["moved"]).days if today and "moved" in dates else 0
        if sec == "Needs you now" and why in ALERT_WHYS and "due" not in f and idle > ALERT_DAYS:
            errors.append(f"T-{n}: nothing has moved for {idle} days and it has no due date: move it out of Needs you now "
                          "to the section of its kind")
        if sec == "Watching" and "due" not in f and idle >= NOTICE_DAYS:
            errors.append(f"T-{n}: an undated notice with no news for {idle} days: move it to Closed as `expired`")
        if "snoozed until" in f and sec == "Needs you now":
            errors.append(f"T-{n} is snoozed: it stays out of Needs you now until its date")
        if "looks done" in f and not re.search(r"\(\d{4}-\d{2}-\d{2}\)", f["looks done"]):
            warnings.append(f"T-{n}: `looks done` should say when, as (YYYY-MM-DD), and link the evidence")
        ask = f.get("ask", "")
        if ask and len(re.findall(r"\S+", ask)) > MAX_ASK_WORDS:
            errors.append(f"T-{n}: `ask` has {len(ask.split())} words (max {MAX_ASK_WORDS}): quote the request, not the email")
        if kind != "watching" and not f.get("matters"):
            warnings.append(f"T-{n} has no `matters` field")
        if kind == "waiting":
            if "next check" not in f:
                warnings.append(f"T-{n} is waiting with no `next check` date")
            elif today and "next check" in dates and dates["next check"] < today:
                warnings.append(f"T-{n}: next check {dates['next check']} has passed: look at it this run")
    return errors, warnings


def items(lines: list[str]) -> list[str]:
    """Bullets that are items, not notes such as `none` / `Cap.` (same rule as the board and the ID checker)."""
    return [b for b in lines if "—" in b or check_task_ids.TASK_RE.match(b)]


def undated_new_notices(prev: "check_task_ids.Radar", cur: "check_task_ids.Radar") -> list[str]:
    """Watching is for dated notices: a new one with no date is either work (`owe`) or only a count."""
    return [f"T-{n}: a new Watching notice needs a `due` date. The user has to act → kind owe; nothing to do → no task, "
            "count it in the journal and give its ID back"
            for n, where in sorted(cur.tasks.items())
            if n not in prev.tasks and where[0][0] == "Watching" and "due" not in cur.fields.get(n, {})]


def borrowed_links(prev: "check_task_ids.Radar", cur: "check_task_ids.Radar") -> list[str]:
    """A carried task whose link turned into another task's link: a copying slip that sends the user to the wrong email."""
    out = []
    for n in sorted(cur.tasks):
        now, before = cur.fields.get(n, {}).get("link", ""), prev.fields.get(n, {}).get("link", "")
        if not now or not before or now == before:
            continue
        other = next((m for m in sorted(cur.tasks) if m != n and prev.fields.get(m, {}).get("link") == now), None)
        if other:
            out.append(f"T-{n}: its link is now T-{other}'s: put back {before}")
    return out


def to_notify(previous: str | None, new: str) -> str:
    """The tasks that entered Needs you now since the previous radar: `T-4, T-9`, `none`, or `unknown`."""
    if previous is None:
        return "unknown (no --previous)"

    def needs(text: str) -> list[int]:
        radar = check_task_ids.parse(text, "")
        return [n for n, where in radar.tasks.items()
                if any(sec == "Needs you now" and "looks done:" not in line for sec, line in where)
                and "looks done" not in radar.fields.get(n, {})]

    before = set(needs(previous))
    return ", ".join(f"T-{n}" for n in needs(new) if n not in before) or "none"


def unsafe(raw: str) -> list[str]:
    """Secrets never reach the registry; email bodies are summarised, not copied."""
    errors = []
    text = MD_ESCAPE_RE.sub(r"\1", raw)
    for label, rx in SECRET_PATTERNS:
        hit = rx.search(text)
        if hit:
            errors.append(f"looks like {label} was copied into the radar: {hit.group(0)[:24]!r}… (safety.md §3)")
    for hit in CARD_RE.finditer(text):
        digits = re.sub(r"\D", "", hit.group(0))
        if 13 <= len(digits) <= 19 and luhn(digits) and not re.search(r"thread-f:" + digits, raw):
            errors.append(f"looks like a card number was copied into the radar: {digits[:4]}… (safety.md §3)")
            break
    if sum(1 for l in text.splitlines() if l.lstrip().startswith(">")) > 1:
        errors.append("more than one quoted line ('>'): quote at most one line of any email")
    return errors


def stand_in(log: str, next_task: int, needs: list[int]) -> str:
    """A picture so far with placeholders for the carried tasks a log names, for when the earlier documents aren't files."""
    day = radar_state.Doc(log).at[:10]
    named = [n for n in sorted(check_task_ids.parse(log, "").tasks) if n < next_task and n not in needs]

    def block(n: int) -> str:
        return f"- T-{n} — (carried)\n  - kind: owe\n  - why: asked-you\n  - matters: carried\n  - since: {day}\n  - moved: {day}\n"

    doc = radar_state.Doc(f"# Radar · {day} 00:00 · scheduled · carried — ok\n## Needs you now\n" + "".join(map(block, needs))
                          + "### I owe\n" + "".join(map(block, named))
                          + f"## Cursors\n- email: {day}T00:00:00Z — ok\n- next_task: T-{next_task}\n- format: 2\n")
    return doc.render()


def check_log(before: str, log: str, config: str | None = None) -> tuple[list[str], list[str], dict[str, int], str]:
    """A `radar log` against the picture so far. Returns the errors, warnings, counts and the new picture."""
    errors = unsafe(log)
    warnings: list[str] = []
    lines = [l.strip() for l in MD_ESCAPE_RE.sub(r"\1", log).splitlines() if l.strip()]
    if not LOG_HEADER_RE.match(lines[0] if lines else ""):
        errors.append("first line is not '# Radar log · YYYY-MM-DD HH:MM · scheduled|interactive · <host> — ok|partial|error'")
    was, now = radar_state.Doc(before), radar_state.Doc(log)
    if now.at[:10] != was.at[:10]:
        errors.append(f"a log belongs to the day of its full radar ({was.at[:10] or 'none'}): the first run of a day writes the full radar")
    elif now.at <= was.at:
        errors.append(f"this log ({now.at}) is not later than the picture it changes ({was.at})")
    for line in lines[1:]:
        if line.startswith("#") and not check_task_ids._section_of(line):
            errors.append(f"unknown section {line[:40]!r}: a log uses the radar's own section headings")
    for name in ("Journal", "Cursors"):
        if not now.sections.get(name):
            errors.append(f"the log has no {name}")
    if not any(b.startswith("next_task:") for b, _ in now.sections.get("Cursors", [])):
        errors.append("the log has no '- next_task: T-<n>' in Cursors")
    # The point of a log: what didn't change is not written again.
    old = {(name, body): fields for name in check_task_ids.TASK_SECTIONS for body, fields in was.sections.get(name, [])}
    for name in check_task_ids.TASK_SECTIONS:
        for body, fields in now.sections.get(name, []):
            n = radar_state.task_id(body)
            if n and old.get((name, body)) == fields:
                errors.append(f"T-{n} has not changed: leave it out of the log")
    ids = [radar_state.task_id(b) for name in check_task_ids.TASK_SECTIONS for b, _ in now.sections.get(name, [])]
    for n in sorted({i for i in ids if i and ids.count(i) > 1}, key=int):
        errors.append(f"T-{n} is in the log twice")
    errors += check_task_ids.parse(log, "log").problems

    after = radar_state.fold(before, [log])
    known_e, known_w, _ = check(before, before, config)
    new_e, new_w, counts = check(before, after, config)
    errors += [e for e in new_e if e not in known_e and e not in errors]
    warnings += [w for w in new_w if w not in known_w]
    return errors, warnings, counts, after


def check(previous: str | None, new: str, config: str | None = None) -> tuple[list[str], list[str], dict[str, int]]:
    errors: list[str] = []
    warnings: list[str] = []
    raw = new
    text = MD_ESCAPE_RE.sub(r"\1", new)
    lines = [l for l in text.splitlines() if l.strip()]

    # Header
    first = lines[0] if lines else ""
    m = HEADER_RE.match(first.strip())
    if not m:
        errors.append("first line is not '# Radar · YYYY-MM-DD HH:MM · scheduled|interactive · <host> — ok|partial|error'")
    else:
        try:
            dt.datetime.strptime(m.group(1) + " " + m.group(2), "%Y-%m-%d %H:%M")
        except ValueError:
            errors.append(f"header date/time is not real: {m.group(1)} {m.group(2)}")

    # Sections: present, in order
    order, body = sections(text)
    missing = [s for s in SECTIONS if s not in order and s not in OPTIONAL]
    if missing:
        errors.append("missing sections: " + ", ".join(missing))
    seen_order = [s for s in SECTIONS if s in order]
    actual = [s for s in order if s in SECTIONS]
    dedup = list(dict.fromkeys(actual))
    if dedup != seen_order:
        errors.append("sections out of order: " + " > ".join(dedup))
    if len(actual) != len(dedup):
        errors.append("a section heading appears twice")

    # Needs you now: at most 5
    needs = items(body.get("Needs you now", []))
    if len(needs) > MAX_NEEDS:
        errors.append(f"Needs you now has {len(needs)} items (max {MAX_NEEDS})")

    # Deadlines are real dates, written `due YYYY-MM-DD`
    for sec in ("Needs you now", "Decide", "I owe", "Waiting on"):
        for b in items(body.get(sec, [])):
            for d in DUE_RE.findall(b):
                d = d.rstrip(".,;)")
                try:
                    dt.date.fromisoformat(d)
                except ValueError:
                    errors.append(f"{sec}: 'due' must be followed by a date YYYY-MM-DD, got {d!r}: {b[:60]!r}")

    # Cursors
    cursors = body.get("Cursors", [])
    for c in cursors:
        if c.startswith("seen:"):
            ids = [x.strip() for x in c[5:].split(",") if x.strip()]
            bad = [x for x in ids if "@" in x or " " in x]
            if bad:
                errors.append(f"seen holds something that is not an opaque id (names, subjects or addresses): {bad[0][:40]!r}")
            continue
        if c.startswith(("next_task:", "format:")):
            continue
        cm = CURSOR_RE.match(c)
        if not cm:
            warnings.append(f"cursor line not in '<source>: <timestamp> — ok|error: …' form: {c[:60]!r}")
        elif not ISO_RE.match(cm.group(2)):
            errors.append(f"cursor {cm.group(1)} is not an ISO timestamp with offset: {cm.group(2)!r}")
    if not any(re.match(r"^email:", c) for c in cursors):
        warnings.append("Cursors has no email cursor")

    errors += unsafe(raw)
    for sec, bullets in body.items():
        for b in bullets:
            if len(b) > LONG_BULLET and sec not in ("Cursors",):
                warnings.append(f"{sec}: a {len(b)}-character line; summarise and link instead of copying: {b[:50]!r}")
    cur_radar = check_task_ids.parse(raw, "new")
    limit = MAX_LINES_TYPED if cur_radar.format >= 2 else MAX_LINES
    if len(lines) > limit:
        warnings.append(f"the radar is {len(lines)} lines (keep it under ~{limit}: summarise, drop stale items)")
    for link in re.findall(r"<?(http://[^\s>]+)", text):
        warnings.append(f"plain http link: {link[:60]}")

    # Human in the loop: the radar never closes a task on evidence, only the user does
    prev_radar = check_task_ids.parse(previous or "", "previous")
    prev_tasks = prev_radar.tasks
    cur_tasks = cur_radar.tasks
    if cur_radar.format >= 2:
        hm = HEADER_RE.match(first.strip())
        day = dt.date.fromisoformat(hm.group(1)) if hm else None
        t_err, t_warn = typed(cur_radar, priorities(config), day)
        errors += t_err + undated_new_notices(prev_radar, cur_radar) + borrowed_links(prev_radar, cur_radar)
        warnings += t_warn
    for n, where in sorted(cur_tasks.items()):
        closed_lines = [line for sec, line in where if sec == "Closed"]
        was_closed = any(sec == "Closed" for sec, _ in prev_tasks.get(n, []))
        if closed_lines and not was_closed:
            reason = MD_ESCAPE_RE.sub(r"\1", closed_lines[0]).rsplit("—", 1)[-1].strip().lower()
            if reason not in CLOSE_REASONS:
                errors.append(f"T-{n} closed as {reason!r}: only the user's close handoff (done / not mine) or "
                              "`expired` closes a task; on evidence, mark it `looks done` instead")
        for sec, line in where:
            m = LOOKS_DONE_RE.search(MD_ESCAPE_RE.sub(r"\1", line))
            if m and not re.search(r"\(\d{4}-\d{2}-\d{2}\)", m.group(1)):
                warnings.append(f"T-{n}: `looks done` should say when, as (YYYY-MM-DD), and link the evidence")
            if m and sec == "Closed":
                errors.append(f"T-{n} is in Closed and marked `looks done`: a closed task needs no mark")
            s = SNOOZED_RE.search(MD_ESCAPE_RE.sub(r"\1", line))
            if s:
                try:
                    dt.date.fromisoformat(s.group(1))
                except ValueError:
                    errors.append(f"T-{n}: `snoozed until` must be followed by a date YYYY-MM-DD, got {s.group(1)!r}")
                if sec == "Needs you now":
                    errors.append(f"T-{n} is snoozed: it stays out of Needs you now until its date")

    # Task IDs
    id_errors, id_warnings, counts = check_task_ids.check(previous, raw)
    errors += id_errors
    warnings += id_warnings
    counts = dict(counts)
    counts["id_errors"] = len(id_errors)
    return errors, warnings, counts


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--previous", type=Path, help="text of the previous full radar (leave out on the first radar)")
    parser.add_argument("--log", type=Path, action="append", default=[], help="a `radar log` written after --previous; repeat for each")
    parser.add_argument("--next", metavar="T-N", help="checking a log without files: `next_task` before this run")
    parser.add_argument("--needs", metavar="T-N,T-N", help="checking a log without files: the tasks in Needs you now before this run, or `none`")
    parser.add_argument("--config", type=Path, help="text of the newest config (checks priority-<n> against its Priorities)")
    parser.add_argument("new", type=Path, help="text of the new radar or radar log, before it is saved (`-`: standard input)")
    args = parser.parse_args(argv)
    try:
        previous = args.previous.read_text(encoding="utf-8") if args.previous else None
        logs = [p.read_text(encoding="utf-8") for p in args.log]
        config = args.config.read_text(encoding="utf-8") if args.config else None
        new = sys.stdin.buffer.read().decode("utf-8") if str(args.new) == "-" else args.new.read_text(encoding="utf-8")
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if logs and previous is None:
        parser.error("--log needs --previous, the full radar it changes")
    if logs:
        previous = radar_state.fold(previous, logs)
    if radar_state.Doc(new).is_log:
        if previous is None:
            if args.next is None or args.needs is None:
                parser.error("a radar log needs --previous (and its --log files), or --next and --needs")
            ids = lambda s: [int(n) for n in re.findall(r"T-(\d+)", s)]  # noqa: E731
            if not ids(args.next) or not (ids(args.needs) or args.needs.strip().lower() == "none"):
                parser.error("--next is a task ID (T-12); --needs is task IDs (T-4,T-9) or `none`")
            previous = stand_in(new, ids(args.next)[0], ids(args.needs))
        errors, warnings, counts, after = check_log(previous, new, config)
    else:
        errors, warnings, counts = check(previous, new, config)
        after = new
    for line in errors:
        print(f"error: {line}")
    for line in warnings:
        print(f"warning: {line}")
    for key, value in counts.items():
        print(f"{key}: {value}")
    print(f"notify: {to_notify(previous, after)}")
    print("result: failed" if errors else "result: ok")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
