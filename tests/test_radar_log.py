"""`radar log`: a run writes what changed, and the current picture is the day's radar plus its logs."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
COS = ROOT / "plugins/chief-of-staff"
FIX = ROOT / "tests/fixtures/radar-log"
RADAR, LOG1, LOG2 = FIX / "radar.md", FIX / "log-1007.md", FIX / "log-1207.md"
sys.path.insert(0, str(COS / "scripts"))
import check_task_ids  # noqa: E402
import radar_state  # noqa: E402


def text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def run(log: str, *args: object) -> tuple[int, str]:
    out = subprocess.run([sys.executable, str(COS / "scripts/check_radar.py"), *map(str, args), "-"],
                         input=log, capture_output=True, text=True)
    return out.returncode, out.stdout + out.stderr


FILES = ("--previous", RADAR, "--log", LOG1)
NO_FILES = ("--next", "T-10", "--needs", "T-4,T-5")


def test_state_is_the_radar_with_its_logs_applied() -> None:
    assert radar_state.fold(text(RADAR), [text(LOG2), "PLACEHOLDER", text(LOG1)]) == text(FIX / "state.md")
    assert radar_state.fold(text(RADAR), []) == text(RADAR)


def test_a_task_no_log_names_is_never_lost_or_changed() -> None:
    before, after = check_task_ids.parse(text(RADAR), ""), check_task_ids.parse(text(FIX / "state.md"), "")
    assert set(before.tasks) | {10} == set(after.tasks)
    for n in (5, 7, 8, 9):
        assert (after.tasks[n], after.fields[n]) == (before.tasks[n], before.fields[n])


def test_a_log_older_than_the_radar_changes_nothing() -> None:
    old = text(LOG2).replace("2026-11-25 12:07", "2026-11-24 12:07")
    assert radar_state.fold(text(RADAR), [old]) == text(RADAR)


@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
def test_the_dashboard_reads_the_same_state() -> None:
    script = """
const R=require("./plugins/chief-of-staff/templates/dashboard/radar.js"),fs=require("fs");
const F="tests/fixtures/radar-log/",rd=n=>fs.readFileSync(F+n,"utf8");
const docs={r:rd("radar.md"),a:rd("log-1007.md"),b:rd("log-1207.md"),x:"PLACEHOLDER",o:rd("log-1207.md").replace("2026-11-25 12:07","2026-11-24 12:07")};
const f=[{id:"b",title:"2026-11-25 1207 radar log"},{id:"x",title:"2026-11-25 1407 radar log"},{id:"r",title:"2026-11-25 0807 radar"},
{id:"a",title:"2026-11-25 1007 radar log"},{id:"o",title:"2026-11-24 1207 radar log"}];
const read=id=>Promise.resolve(docs[id]);
Promise.all([R.newestRadar(f,read),R.newestRadar([f[2]],read)]).then(([r,alone])=>{const m=R.parseRadar(r.text,"gmail");
console.log(JSON.stringify({text:r.text,file:r.file.title,at:m.at,errors:m.errors,todo:m.todo.map(x=>x.id),done:m.todo.filter(x=>x.looksDone).map(x=>x.id),alone:alone.text===docs.r}))});
"""
    out = subprocess.run(["node", "-e", script], cwd=ROOT, capture_output=True, text=True, check=True)
    got = json.loads(out.stdout)
    assert got.pop("text") == text(FIX / "state.md")
    assert got == {"file": "2026-11-25 1207 radar log", "at": "2026-11-25T12:07", "errors": "calendar auth expired.",
                   "todo": ["T-10", "T-5", "T-4"], "done": ["T-4"], "alone": True}


@pytest.mark.parametrize("args", [FILES, NO_FILES], ids=["files", "no-files"])
def test_a_good_log_passes_and_names_only_what_is_new(args: tuple) -> None:
    code, out = run(text(LOG2), *args)
    assert code == 0 and "error:" not in out and "notify: T-10" in out.splitlines(), out


@pytest.mark.parametrize("args", [("--previous", RADAR), NO_FILES], ids=["files", "no-files"])
def test_a_quiet_log_is_short_and_silent(args: tuple) -> None:
    code, out = run(text(LOG1), *args)
    assert code == 0 and "notify: none" in out.splitlines(), out
    assert len(text(LOG1).splitlines()) < 15


BROKEN = {
    "task id skipped": ("T-10 —", "T-12 —", "skip numbers"),
    "next_task not moved on": ("next\\_task: T-11", "next_task: T-10", "next_task T-10 is not above"),
    "no next_task": ("- next\\_task: T-11\n", "", "no '- next_task"),
    "no why": ("  - why: asked-you\n", "", "T-10 in Needs you now has no why"),
    "closed on evidence": ("2026-11-25 — done\n", "2026-11-25 — resolved\n", "T-6 closed as 'resolved'"),
    "own heading": ("### I owe", "## Changed tasks", "unknown section"),
    "another day": ("# Radar log · 2026-11-25", "# Radar log · 2026-11-26", "the first run of a day writes the full radar"),
    "a password": ("she files it today", "password: hunter22", "a password"),
    "no journal": ("## Journal", "## Trace", "the log has no Journal"),
}


@pytest.mark.parametrize("name", sorted(BROKEN))
@pytest.mark.parametrize("args", [FILES, NO_FILES], ids=["files", "no-files"])
def test_a_broken_log_fails(name: str, args: tuple) -> None:
    old, new, want = BROKEN[name]
    assert old in text(LOG2)
    if name == "another day" and args is NO_FILES:
        pytest.skip("the day of the full radar is only known with its file")
    code, out = run(text(LOG2).replace(old, new), *args)
    assert code == 1 and want in out, out


def test_copying_an_unchanged_task_fails() -> None:
    task = text(RADAR).split("### I owe\n")[1].split("### Waiting on")[0]
    code, out = run(text(LOG1).replace("## Cursors", "### I owe\n" + task + "\n## Cursors"), "--previous", RADAR)
    assert code == 1 and "T-6 has not changed: leave it out of the log" in out


def test_problems_from_before_are_not_blamed_on_the_log(tmp_path: Path) -> None:
    bad = tmp_path / "radar.md"
    bad.write_text(text(RADAR).replace("  - why: priority-1\n", ""), encoding="utf-8")
    assert run(text(LOG1), "--previous", bad)[0] == 0


def test_a_full_radar_is_checked_against_the_state_not_the_morning() -> None:
    """The next day's full radar must carry T-10, which only a log knows."""
    nextday = text(RADAR).replace("2026-11-25", "2026-11-26")
    code, out = run(nextday, "--previous", RADAR, "--log", LOG1, "--log", LOG2)
    assert code == 1 and "T-10 was open and is gone" in out


def test_a_log_needs_something_to_be_checked_against() -> None:
    assert run(text(LOG1))[0] == 2
    assert run(text(LOG1), "--next", "T-10")[0] == 2
    assert run(text(LOG1), "--log", LOG1)[0] == 2
