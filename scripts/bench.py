#!/usr/bin/env python3
"""Benchmark a plugin's skills: tokens used and quality of the output.

    python3 scripts/bench.py run --out base.json --ref main --tag dev --runs 4
    python3 scripts/bench.py run --out new.json --tag dev --runs 4
    python3 scripts/bench.py compare base.json new.json

`run` copies the plugin (the working tree, or a git ref with --ref), lays the
working tree's evals over it so every version is graded by the same suite, and
runs `claude plugin eval` on it. Each run gives:

- tokens: everything the model processed (input + cache writes + cache reads +
  output), added over the run's requests, from the trace;
- quality: the weighted share of the case's graders that passed (0 to 1).

A case's figure is the mean of its runs and the total is the mean of the cases,
so every case weighs the same. `compare` gives the change with a 95% bootstrap
interval (runs resampled inside each case). A run that failed to start, or that
opened the graders (`peeked`), is reported and left out; one that hit a limit
counts. Needs bubblewrap and socat. Standard library only.
"""

from __future__ import annotations

import argparse
import concurrent.futures as cf
import json
import random
import re
import shutil
import statistics as st
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KEYS = ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "output_tokens")


def snapshot(plugin: str, ref: str | None, dest: Path) -> Path:
    """The plugin at `ref` (or as it is on disk) with the working tree's evals."""
    src, out = ROOT / "plugins" / plugin, dest / plugin
    if ref:
        tar = subprocess.run(["git", "-C", str(ROOT), "archive", ref, f"plugins/{plugin}"], check=True, capture_output=True).stdout
        subprocess.run(["tar", "-x", "-C", str(dest)], input=tar, check=True)
        (dest / "plugins" / plugin).rename(out)
        shutil.rmtree(out / "evals", ignore_errors=True)
    else:
        shutil.copytree(src, out, ignore=shutil.ignore_patterns("evals", "__pycache__"))
    shutil.copytree(src / "evals", out / "evals", ignore=shutil.ignore_patterns("results"))
    return out


def tags(case: Path) -> set[str]:
    match = re.search(r"^tags: \[(.*)\]$", (case / "prompt.md").read_text(encoding="utf-8"), flags=re.M)
    return {t.strip() for t in match.group(1).split(",")} if match else set()


def read_trace(path: Path) -> dict:
    """Token usage, turns and the files the run opened, from a trace."""
    usage, turns, peeked, reads = dict.fromkeys(KEYS, 0), 0, False, []
    for line in path.read_text(encoding="utf-8").splitlines():
        event = json.loads(line)
        if event.get("type") == "result":
            usage = {k: event["usage"].get(k, 0) for k in KEYS}
        elif event.get("type") == "assistant":
            for block in event["message"]["content"]:
                if block.get("type") == "tool_use":
                    turns += 1
                    call = json.dumps(block["input"], ensure_ascii=False)
                    peeked |= "graders" in call or "/evals/" in call
                    reads += re.findall(r"references/[a-z-]+\.md|skills/[a-z-]+/SKILL\.md|scripts/[a-z_]+\.py", call)
    return {"tokens": sum(usage.values()), **usage, "tool_calls": turns, "peeked": peeked, "reads": reads}


def run_case(plugin: Path, case: str, args: argparse.Namespace, work: Path) -> list[dict]:
    result = work / f"{case}.json"
    cmd = ["claude", "plugin", "eval", str(plugin), "--trust-plugin", "--no-publish", "--scaffold",
           "--allow-tools", "Bash", "Write", "--model", args.model, "--judge-model", args.judge_model,
           "--ablation", "none", "--runs", str(args.runs), "-j", str(min(args.runs, 8)), "--case", case,
           "--keep-temp", "--threshold", "0", "--json", str(result), "--output-dir", str(work / f"out-{case}")]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if not result.is_file():
        raise SystemExit(f"{case}: no result\n{proc.stdout}\n{proc.stderr}")
    rows = []
    for run in json.loads(result.read_text(encoding="utf-8"))["cases"][0]["arms"]["with"]:
        trace = Path(run["tracePath"])
        row = read_trace(trace) if trace.is_file() else {"tokens": 0, "peeked": False}
        row.update(case=case, quality=run["score"], cost=run["costUsd"] - run.get("judgeCostUsd", 0),
                   seconds=run["durationSeconds"], error=run.get("error"),
                   failed=[g["name"] for g in run["graders"] if not g["passed"]])
        rows.append(row)
        temp = trace.parent.parent
        if temp.name.startswith("claude-eval-"):
            if args.keep_traces and trace.is_file():
                Path(args.keep_traces).mkdir(parents=True, exist_ok=True)
                shutil.copy(trace, Path(args.keep_traces) / f"{case}-{len(rows)}.jsonl")
            subprocess.run(["chmod", "-R", "u+rwX", str(temp)], check=False)
            shutil.rmtree(temp, ignore_errors=True)
    return rows


def usable(rows: list[dict]) -> dict[str, list[dict]]:
    cases: dict[str, list[dict]] = {}
    for row in rows:
        if row["tokens"] and not row["peeked"]:
            cases.setdefault(row["case"], []).append(row)
    return cases


def total(cases: dict[str, list[dict]], key: str) -> float:
    return st.mean(st.mean(r[key] for r in rows) for rows in cases.values())


def run(args: argparse.Namespace) -> None:
    evals = ROOT / "plugins" / args.plugin / "evals"
    cases = sorted(p.parent.name for p in evals.glob("*/prompt.md")
                   if (args.tag in tags(p.parent)) and (not args.case or p.parent.name in args.case))
    with tempfile.TemporaryDirectory(prefix="bench-") as tmp:
        plugin = snapshot(args.plugin, args.ref, Path(tmp))
        with cf.ThreadPoolExecutor(args.parallel) as pool:
            rows = [r for rs in pool.map(lambda c: run_case(plugin, c, args, Path(tmp)), cases) for r in rs]
    Path(args.out).write_text(json.dumps({"ref": args.ref or "working tree", "model": args.model,
                                          "judge": args.judge_model, "rows": rows}, indent=1), encoding="utf-8")
    good = usable(rows)
    print(f"{'case':22}{'n':>3}{'tokens':>10}{'output':>8}{'calls':>7}{'cost $':>9}{'quality':>9}  failed graders")
    for case, rs in good.items():
        fails: dict[str, int] = {}
        for r in rs:
            for name in r["failed"]:
                fails[name] = fails.get(name, 0) + 1
        mean = lambda k: st.mean(r[k] for r in rs)  # noqa: E731
        print(f"{case:22}{len(rs):>3}{mean('tokens'):>10,.0f}{mean('output_tokens'):>8,.0f}{mean('tool_calls'):>7.1f}"
              f"{mean('cost'):>9.4f}{mean('quality'):>9.3f}  " + ", ".join(f"{k}×{v}" for k, v in sorted(fails.items(), key=lambda x: -x[1])))
    print(f"{'MEAN':22}{'':>3}{total(good, 'tokens'):>10,.0f}{total(good, 'output_tokens'):>8,.0f}"
          f"{total(good, 'tool_calls'):>7.1f}{total(good, 'cost'):>9.4f}{total(good, 'quality'):>9.3f}")
    left_out = [(r["case"], r["error"] or "peeked") for r in rows if not r["tokens"] or r["peeked"]]
    errors = [(r["case"], r["error"]) for r in rows if r["error"] and r["tokens"]]
    print(f"left out: {left_out or 'none'} · counted with an error: {errors or 'none'}")


def compare(args: argparse.Namespace) -> None:
    old, new = (usable([r for f in arg.split(",") for r in json.loads(Path(f).read_text(encoding="utf-8"))["rows"]])
                for arg in (args.old, args.new))
    cases = sorted(set(old) & set(new))
    old, new = {c: old[c] for c in cases}, {c: new[c] for c in cases}
    rng = random.Random(0)
    print(f"{'case':22}{'tokens':>22}{'':>8}{'quality':>16}")
    for c in cases:
        a, b, q, p = (st.mean(r[k] for r in s[c]) for k, s in (("tokens", old), ("tokens", new), ("quality", old), ("quality", new)))
        print(f"{c:22}{a:>10,.0f} → {b:>9,.0f}{b / a - 1:>8.0%}{q:>9.3f} → {p:.3f}")
    rows = [r for side in (old, new) for rs in side.values() for r in rs]
    for key in ("tokens", "output_tokens", "cost", "quality", "manners", "requests"):  # the last two: store_bench.py
        if not all(key in r for r in rows):
            continue
        a, b = total(old, key), total(new, key)
        boot = sorted(total({c: rng.choices(r, k=len(r)) for c, r in new.items()}, key)
                      / total({c: rng.choices(r, k=len(r)) for c, r in old.items()}, key) - 1 for _ in range(2000))
        print(f"{key:14}{a:>12,.4g} → {b:<12,.4g}{b / a - 1:+.1%}  (95% {boot[50]:+.1%} to {boot[1949]:+.1%})")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--plugin", default="chief-of-staff")
    r.add_argument("--ref", help="git ref of the plugin to measure (default: the working tree)")
    r.add_argument("--out", required=True)
    r.add_argument("--tag", default="bench")
    r.add_argument("--case", nargs="*")
    r.add_argument("--runs", type=int, default=4)
    r.add_argument("--parallel", type=int, default=4, help="cases at once; each runs --runs agents")
    r.add_argument("--model", default="claude-haiku-5-5")
    r.add_argument("--judge-model", default="claude-sonnet-5-6")
    r.add_argument("--keep-traces", help="folder to copy the traces to")
    r.set_defaults(func=run)
    c = sub.add_parser("compare", help="each side is one result file, or several joined with commas")
    c.add_argument("old")
    c.add_argument("new")
    c.set_defaults(func=compare)
    args = parser.parse_args()
    args.func(args)
    return 0


if __name__ == "__main__":
    sys.exit(main())
