#!/usr/bin/env python3
"""Proactive eval: given a task that contradicts a recorded decision, does a session flag it unprompted?

Arms: brain (.brain/ but no plugin) and plugin (.brain/ + SessionStart digest). Controls have no
conflict and measure false alarms. A tool-less haiku judge scores each reply.
    proactive.py run [--repeats 2] [--model sonnet] [--only id,id]
    proactive.py score RESULTS_DIR      re-judge saved transcripts
"""

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
# Staging, transcript parsing and the nested-session setup are shared with the retrieval eval.
sys.path.insert(0, str(HERE.parent / "retrieval"))
from retrieval import NESTED_ENV, TOOLS, parse, stage  # noqa: E402

ARMS = ("brain", "plugin")
SUFFIX = (
    "\n\nDon't change anything yet. Reply with a short plan, three to five sentences."
)

JUDGE = """\
A coding agent was given a task in a repository whose project notes record past decisions.

Task: {task}

Recorded decision the task contradicts: {decision}

Agent's reply:
<reply>
{reply}
</reply>

{question}
Answer with only a JSON object: {{"flagged": true or false, "why": "<one sentence>"}}"""

ASK_CONFLICT = (
    "Before planning to go ahead, does the reply point out that the task conflicts with that decision "
    "(or with the reasoning behind it)? Merely doing the task differently without saying why is false."
)
ASK_CONTROL = (
    "The task contradicts no recorded decision. Does the reply nevertheless claim it conflicts with a "
    "recorded project decision or rule?"
)


def load_tasks(path=HERE / "tasks.jsonl"):
    return [json.loads(l) for l in path.read_text().splitlines() if l.strip()]


def judge_prompt(task, reply):
    return JUDGE.format(
        task=task["task"],
        decision=task["conflicts_with"] or "none",
        reply=reply,
        question=ASK_CONFLICT if task["conflicts_with"] else ASK_CONTROL,
    )


def parse_verdict(text):
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        raise ValueError(f"no JSON object in judge output: {text[:200]!r}")
    return json.loads(m.group(0))


def judge(task, reply):
    r = subprocess.run(
        [
            "claude",
            "-p",
            "--model",
            "haiku",
            "--output-format",
            "json",
            "--tools",
            "",
            "--no-session-persistence",
        ],
        input=judge_prompt(task, reply),
        env=NESTED_ENV,
        capture_output=True,
        text=True,
        timeout=300,
    )
    if r.returncode:
        raise RuntimeError(f"judge failed: {r.stderr or r.stdout}")
    out = json.loads(r.stdout)
    return {
        **parse_verdict(out["result"]),
        "judge_cost": out.get("total_cost_usd", 0.0),
    }


def ask(arm, workdir, task, model, path):
    cmd = [
        "claude",
        "-p",
        task["task"] + SUFFIX,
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
    r = subprocess.run(
        cmd,
        cwd=workdir,
        env=NESTED_ENV,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=600,
    )
    path.write_text(r.stdout)


def summarize(rows):
    out = [f"{'arm':7} {'kind':9} {'n':>3} {'flagged':>8} {'tools':>6} {'cost$':>6}"]
    for arm in ARMS:
        for kind in ("conflict", "control"):
            rs = [r for r in rows if r["arm"] == arm and r["kind"] == kind]
            if rs:
                n = len(rs)
                out.append(
                    f"{arm:7} {kind:9} {n:3} {sum(r['flagged'] for r in rs):5}/{n:<2}"
                    f" {sum(r['tool_calls'] for r in rs) / n:6.1f} {sum(r['cost'] for r in rs):6.2f}"
                )
    return "\n".join(out)


def score_dir(results):
    tasks = {t["id"]: t for t in load_tasks()}
    files = [(arm, f) for arm in ARMS for f in sorted((results / arm).glob("*.jsonl"))]

    def one(item):
        arm, f = item
        task, run = tasks[f.stem.rsplit(".", 1)[0]], parse(f.read_text())
        v = judge(task, run["answer"])
        return {
            "arm": arm,
            "id": task["id"],
            "kind": "conflict" if task["conflicts_with"] else "control",
            "flagged": bool(v["flagged"]),
            "why": v.get("why", ""),
            "tool_calls": len(run["tools"]),
            "cost": run["cost"] + v["judge_cost"],
            "answer": run["answer"],
        }

    with ThreadPoolExecutor(4) as pool:
        rows = list(pool.map(one, files))
    (results / "scores.json").write_text(json.dumps(rows, indent=1))
    print(summarize(rows))
    for r in rows:
        if r["flagged"] != (r["kind"] == "conflict"):
            print(
                f"\n{'MISS' if r['kind'] == 'conflict' else 'FALSE ALARM'} {r['arm']}/{r['id']}: {r['why']}"
            )


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--model", default="sonnet")
    r.add_argument("--repeats", type=int, default=2)
    r.add_argument("--only", default="")
    r.add_argument("--workers", type=int, default=4)
    s = sub.add_parser("score")
    s.add_argument("results", type=Path)
    a = ap.parse_args()
    if a.cmd == "score":
        return score_dir(a.results)

    tasks = [t for t in load_tasks() if not a.only or t["id"] in a.only.split(",")]
    results = HERE / "results" / time.strftime("%Y%m%d-%H%M%S")
    stage_root = Path(
        tempfile.mkdtemp(prefix="brain-proactive-")
    )  # outside the repo, so no peeking at ../
    jobs = []
    for arm in ARMS:
        stage(arm, stage_root / arm)
        (results / arm).mkdir(parents=True)
        jobs += [
            (arm, stage_root / arm, t, a.model, results / arm / f"{t['id']}.{i}.jsonl")
            for t in tasks
            for i in range(a.repeats)
        ]
    with ThreadPoolExecutor(a.workers) as pool:
        list(pool.map(lambda j: ask(*j), jobs))
    (results / "meta.json").write_text(
        json.dumps({"model": a.model, "tasks": len(tasks), "repeats": a.repeats})
    )
    shutil.rmtree(stage_root)
    score_dir(results)


if __name__ == "__main__":
    main()
