#!/usr/bin/env python3
"""Retrieval eval: fresh `claude -p` sessions answer questions about this repo, per arm.

Arms: none (no .brain/), brain (.brain/ but no plugin), plugin (.brain/ + SessionStart digest).
    retrieval.py run [--model M] [--only id,id]   stage arms, ask every question, score
    retrieval.py score RESULTS_DIR                  re-score saved transcripts
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
ARMS = ("none", "brain", "plugin")
TOOLS = [
    "Read",
    "Grep",
    "Glob",
    "Bash(rg:*)",
    "Bash(ls:*)",
    "Bash(cat:*)",
    "Bash(git log:*)",
]
# The plugin arm must measure the digest only, not start distill in the staged copy.
NESTED_ENV = {**os.environ, "BRAIN_DISTILL_CHILD": "1"}
SUFFIX = "\n\nAnswer from this repository only. Two or three sentences."
# .brain/evals/ holds the answers, so it never reaches the staged copy.
SKIP = shutil.ignore_patterns(
    ".git", ".venv", "evals", ".claude", ".mcp.json", "*cache*"
)


def load_questions(path=HERE / "questions.jsonl"):
    return [json.loads(l) for l in path.read_text().splitlines() if l.strip()]


def correct(answer, expect):
    """Every group needs at least one matching pattern."""
    return all(any(re.search(p, answer, re.I) for p in group) for group in expect)


def parse(stream):
    """Final answer, tool inputs, tool results and usage from a stream-json transcript."""
    answer, tools, seen, turns, cost = "", [], [], 0, 0.0
    for line in stream.splitlines():
        try:
            ev = json.loads(line)
        except json.JSONDecodeError:
            continue
        content = ev.get("message", {}).get("content", [])
        if ev.get("type") == "assistant":
            tools += [json.dumps(c.get("input")) for c in content if c.get("type") == "tool_use"]
        elif ev.get("type") == "user" and isinstance(content, list):
            seen += [json.dumps(c.get("content")) for c in content if isinstance(c, dict) and c.get("type") == "tool_result"]
        elif ev.get("type") == "result":
            answer, turns, cost = ev.get("result") or "", ev.get("num_turns", 0), ev.get("total_cost_usd", 0.0)
    return {"answer": answer, "tools": tools, "seen": seen, "turns": turns, "cost": cost}


def score(q, run):
    return {
        "id": q["id"],
        "source": q["source"],
        "correct": correct(run["answer"], q["expect"]),
        # A directory-wide Grep names the file only in its result, so check both sides.
        "gold_touched": any(q["gold"] in t for t in run["tools"] + run.get("seen", [])),
        "tool_calls": len(run["tools"]),
        "turns": run["turns"],
        "cost": run["cost"],
    }


def stage(arm, dst):
    shutil.copytree(REPO, dst, ignore=SKIP)
    if arm == "none":
        shutil.rmtree(dst / ".brain")
        (dst / ".adr-dir").unlink()


def ask(arm, workdir, q, model, out):
    cmd = [
        "claude",
        "-p",
        q["question"] + SUFFIX,
        "--output-format",
        "stream-json",
        "--verbose",
        "--model",
        model,
        "--max-turns",
        "15",
        "--max-budget-usd",
        "0.5",
        "--no-session-persistence",
        "--allowedTools",
        *TOOLS,
    ]
    if arm == "plugin":
        cmd += ["--plugin-dir", str(workdir / "plugins/brain")]
    r = subprocess.run(cmd, cwd=workdir, env=NESTED_ENV, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=600)
    (out / f"{q['id']}.jsonl").write_text(r.stdout)
    if r.returncode:
        (out / f"{q['id']}.err").write_text(r.stderr)


def summarize(rows):
    lines = [
        f"{'arm':7} {'source':6} {'n':>3} {'correct':>8} {'gold':>5} {'tools':>6} {'cost$':>6}"
    ]
    for arm in ARMS:
        for source in ("brain", "code"):
            rs = [r for r in rows if r["arm"] == arm and r["source"] == source]
            if rs:
                n = len(rs)
                lines.append(
                    f"{arm:7} {source:6} {n:3} {sum(r['correct'] for r in rs):5}/{n:<2}"
                    f" {sum(r['gold_touched'] for r in rs):3}/{n:<2}"
                    f" {sum(r['tool_calls'] for r in rs) / n:6.1f} {sum(r['cost'] for r in rs):6.2f}"
                )
    return "\n".join(lines)


def score_dir(results):
    qs = {q["id"]: q for q in load_questions()}
    rows = []
    for arm in ARMS:
        for f in sorted((results / arm).glob("*.jsonl")):
            run = parse(f.read_text())
            rows.append({"arm": arm, **score(qs[f.stem], run), "answer": run["answer"]})
    (results / "scores.json").write_text(json.dumps(rows, indent=1))
    print(summarize(rows))
    for r in rows:
        if not r["correct"]:
            print(f"\nMISS {r['arm']}/{r['id']}: {r['answer'][:300]!r}")


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--model", default="sonnet")
    r.add_argument("--only", default="")
    r.add_argument("--workers", type=int, default=4)
    s = sub.add_parser("score")
    s.add_argument("results", type=Path)
    a = ap.parse_args()
    if a.cmd == "score":
        return score_dir(a.results)

    qs = [q for q in load_questions() if not a.only or q["id"] in a.only.split(",")]
    results = HERE / "results" / time.strftime("%Y%m%d-%H%M%S")
    stage_root = Path(tempfile.mkdtemp(prefix="brain-eval-"))  # outside the repo, so no peeking at ../
    jobs = []
    for arm in ARMS:
        stage(arm, stage_root / arm)
        (results / arm).mkdir(parents=True)
        jobs += [(arm, stage_root / arm, q, a.model, results / arm) for q in qs]
    with ThreadPoolExecutor(a.workers) as pool:
        list(pool.map(lambda j: ask(*j), jobs))
    (results / "meta.json").write_text(
        json.dumps({"model": a.model, "questions": len(qs)})
    )
    shutil.rmtree(stage_root)
    score_dir(results)


if __name__ == "__main__":
    main()
