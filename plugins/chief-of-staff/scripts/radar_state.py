#!/usr/bin/env python3
"""The current picture: a full radar with the day's `radar log` documents applied to it.

    python3 radar_state.py RADAR [LOG ...]

RADAR and LOG are the text of registry documents (Markdown, or what a storage
connector reads back from a Google Doc). Prints one radar document. The logs
are applied by the time in their header, whatever order they are given in; a
file without a `# Radar log ·` header is a stub and is skipped, and so is a log
older than the radar. The rules are *`radar log`* in references/radar-format.md;
templates/dashboard/radar.js (`applyLogs`) follows the same ones, and the tests
hold both to the same output. Standard library only; Python 3.8+.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_task_ids  # noqa: E402  (same folder)

HEAD_RE = re.compile(r"^\s*#?\s*Radar( log)? · (\d{4}-\d{2}-\d{2} \d{2}:\d{2})(.*)$")
LAYOUT = [("Owner", "## Owner"), ("Journal", "## Journal"), ("Needs you now", "## Needs you now"),
          ("Decide", "## Decide"), ("Today", "## Today"), ("Open loops", "## Open loops"), ("I owe", "### I owe"),
          ("Waiting on", "### Waiting on"), ("Closed", "### Closed (last 14 days)"), ("Moving", "## Moving"),
          ("Watching", "## Watching"), ("Handoff", "## Handoff"), ("Cursors", "## Cursors")]
REPLACED = ("Journal", "Today", "Moving")  # a log that has one of these has all of it
HANDOFF_RE = re.compile(r"^(?:open|done):\s*(.+?)(?:\s+—.*)?$")


class Doc:
    def __init__(self, text: str) -> None:
        first = next((l for l in check_task_ids.MD_ESCAPE_RE.sub(r"\1", text or "").splitlines() if l.strip()), "")
        m = HEAD_RE.match(first)
        self.is_log = bool(m and m.group(1))
        self.at = m.group(2) if m else ""
        self.tail = m.group(3).strip() if m else ""
        self.sections: dict[str, list[tuple[str, dict[str, str]]]] = {}
        for line in (text or "").splitlines():
            name = check_task_ids._section_of(line)
            if name:
                self.sections.setdefault(name, [])
        for section, body, parent in check_task_ids.walk(text):
            if section is None:
                continue
            if parent is None:
                self.sections[section].append((body, {}))
                continue
            f = check_task_ids.FIELD_RE.match(body)
            if f:
                self.sections[section][-1][1].setdefault(f.group("key").strip(), f.group("value").strip())

    def render(self) -> str:
        out = [f"# Radar · {self.at} {self.tail}".rstrip()]
        for name, heading in LAYOUT:
            if name == "Owner" and not self.sections.get(name):
                continue
            out += ([""] if heading.startswith("## ") else []) + [heading]
            for body, fields in self.sections.get(name, []):
                out.append(f"- {body}")
                out += [f"  - {k}: {v}" for k, v in fields.items()]
        return "\n".join(out) + "\n"


def task_id(body: str) -> str | None:
    m = check_task_ids.TASK_RE.match(body)
    return m.group("n") if m else None


def _apply(state: Doc, log: Doc) -> None:
    state.at, state.tail = log.at, log.tail
    for name in REPLACED:
        if name in log.sections:
            state.sections[name] = log.sections[name]
    for name in check_task_ids.TASK_SECTIONS:
        entering = []
        for body, fields in log.sections.get(name, []):
            n = task_id(body)
            if n is None:
                continue  # "none": the log has nothing to say about this section
            here = state.sections.setdefault(name, [])
            at = next((i for i, (b, _) in enumerate(here) if task_id(b) == n), None)
            if at is not None:
                here[at] = (body, fields)  # same section: it keeps its place
                continue
            for other in check_task_ids.TASK_SECTIONS:
                if other in state.sections:
                    state.sections[other] = [x for x in state.sections[other] if task_id(x[0]) != n]
            entering.append((body, fields))
        if entering:
            kept = [x for x in state.sections[name] if task_id(x[0]) or "—" in x[0]]  # a "none" note goes
            # What just came into Needs you now ranks first; elsewhere new tasks go last.
            state.sections[name] = entering + kept if name == "Needs you now" else kept + entering
    hand = state.sections.setdefault("Handoff", [])
    for body, fields in log.sections.get("Handoff", []):
        m = HANDOFF_RE.match(body)
        if not m or m.group(1).lower() == "none":
            continue
        hand[:] = [x for x in hand if not (k := HANDOFF_RE.match(x[0])) or k.group(1) not in (m.group(1), "none")]
        hand.append((body, fields))
    cursors = state.sections.setdefault("Cursors", [])
    for body, fields in log.sections.get("Cursors", []):
        key, _, value = body.partition(":")
        at = next((i for i, (b, _) in enumerate(cursors) if b.partition(":")[0] == key), None)
        if at is None:
            cursors.append((body, fields))
            continue
        if key == "seen":
            ids = [x.strip() for x in (cursors[at][0].partition(":")[2] + "," + value).split(",")]
            body = "seen: " + ", ".join(dict.fromkeys(i for i in ids if i))
        cursors[at] = (body, fields)


def fold(radar: str, logs: list[str]) -> str:
    """The radar with every later log applied, oldest first. No logs: the text as it came."""
    state = Doc(radar)
    todo = sorted((d for d in map(Doc, logs) if d.is_log and d.at > state.at), key=lambda d: d.at)
    if not todo:
        return radar
    for log in todo:
        _apply(state, log)
    return state.render()


def main(argv: list[str]) -> int:
    if not argv or argv[0].startswith("-"):
        print(__doc__.strip())
        return 0 if argv else 2
    try:
        texts = [Path(p).read_text(encoding="utf-8") for p in argv]
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(fold(texts[0], texts[1:]), end="")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
