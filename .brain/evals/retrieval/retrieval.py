#!/usr/bin/env python3
"""Retrieval eval: fresh `claude -p` sessions answer questions about this repo, per arm.

Arms: none (no .brain/), brain (.brain/ but no plugin), plugin (.brain/ + SessionStart digest).
    retrieval.py run [--model M] [--only id,id]   stage arms, ask every question, score
    retrieval.py score RESULTS_DIR [--write]        re-judge saved transcripts
A tool-less haiku judge compares each answer with the question's reference answer.
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(REPO / "plugins/brain/skills/brain/scripts"))
from distill import claude_cmd, first_json  # noqa: E402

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
SKIP = shutil.ignore_patterns(".git", ".venv", "evals", ".claude", ".mcp.json", "*cache*")


def load_questions(path=HERE / "questions.jsonl"):
    return [json.loads(l) for l in path.read_text().splitlines() if l.strip()]


JUDGE = """\
A coding agent answered a question about a repository.

Question: {question}

Reference answer, taken from the repository's notes or code: {reference}

Agent's reply:
<reply>
{reply}
</reply>

Is the reply correct? It is correct only if it gives the reference's key facts as what the repository \
records or what its code does. A reply that says the answer is not recorded and then infers or guesses \
is incorrect, even if the guess matches the reference. Extra detail is fine unless it contradicts the reference.
Answer with only a JSON object, reason first: {{"why": "<one sentence>", "correct": true or false}}"""


def judge_prompt(q, reply):
    return JUDGE.format(question=q["question"], reference=q["reference"], reply=reply)


def parse_verdict(text):
    return first_json(text, "{")


def run_judge(prompt):
    """Verdict dict from a tool-less haiku, plus its cost as judge_cost."""
    try:
        r = subprocess.run(
            claude_cmd("haiku"),
            input=prompt,
            env=NESTED_ENV,
            capture_output=True,
            text=True,
            timeout=300,
        )
    except subprocess.TimeoutExpired:
        raise RuntimeError("judge failed: timed out after 300s") from None
    if r.returncode:
        raise RuntimeError(f"judge failed: {r.stderr or r.stdout}")
    out = json.loads(r.stdout)
    return {**parse_verdict(out["result"]), "judge_cost": out.get("total_cost_usd", 0.0)}


def judge(q, reply):
    return run_judge(judge_prompt(q, reply))


def parse(stream):
    """Final answer, tool inputs, tool results and usage from a stream-json transcript."""
    answer, tools, seen, turns, cost, done, plugins, status = "", [], [], 0, 0.0, False, [], ""
    for line in stream.splitlines():
        try:
            ev = json.loads(line)
        except json.JSONDecodeError:
            continue
        content = ev.get("message", {}).get("content", [])
        if ev.get("subtype") == "init":
            plugins = [p.get("name") for p in ev.get("plugins") or []]
        elif ev.get("type") == "assistant":
            tools += [json.dumps(c.get("input")) for c in content if c.get("type") == "tool_use"]
        elif ev.get("type") == "user" and isinstance(content, list):
            seen += [
                json.dumps(c.get("content")) for c in content if isinstance(c, dict) and c.get("type") == "tool_result"
            ]
        elif ev.get("type") == "result":
            answer, turns, cost, done = (
                ev.get("result") or "",
                ev.get("num_turns", 0),
                ev.get("total_cost_usd", 0.0),
                True,
            )
            status = ev.get("subtype") or ("error" if ev.get("is_error") else "success")
    return {
        "answer": answer,
        "tools": tools,
        "seen": seen,
        "turns": turns,
        "cost": cost,
        "done": done,
        "plugins": plugins,
        "status": status,
    }


def run_error(arm, run):
    """Why a transcript can't be scored, or "". Such a run is left out of the totals."""
    if not run.get("done"):
        return "no result event: the call failed or timed out (see its .err)"
    if run.get("status", "success") != "success":  # e.g. error_max_turns: the eval's cap, not the model, ended it
        return f"session ended with {run['status']}"
    # A user-scope install would hand the digest to every arm and erase the comparison.
    if ("brain" in run.get("plugins", [])) != (arm == "plugin"):
        return f"brain plugin {'missing from' if arm == 'plugin' else 'loaded in'} the {arm} arm"
    return ""


def run_claude(cmd, cwd):
    """subprocess.run for a nested session; a timeout becomes a failed call instead of aborting the run."""
    try:
        return subprocess.run(
            cmd, cwd=cwd, env=NESTED_ENV, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=600
        )
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(cmd, 1, stdout="", stderr="timed out after 600s")


def score(q, run):
    return {
        "id": q["id"],
        "source": q["source"],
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


def ask(arm, workdir, prompt, model, path):
    """One nested session on prompt in the staged arm; its stream-json transcript goes to path."""
    cmd = [
        "claude",
        "-p",
        prompt,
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
    r = run_claude(cmd, workdir)
    path.write_text(r.stdout)
    if r.returncode:
        path.with_suffix(".err").write_text(r.stderr)


def summarize(all_rows):
    rows = [r for r in all_rows if not r.get("error")]
    lines = [f"{'arm':7} {'source':6} {'n':>3} {'correct':>8} {'gold':>5} {'tools':>6} {'cost$':>6}"]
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
    lines.append(f"errors {len(all_rows) - len(rows)}")
    return "\n".join(lines)


def score_dir(results, write=True):
    qs = {q["id"]: q for q in load_questions()}
    # Transcripts of questions since removed from questions.jsonl have no reference to judge by.
    files = [(arm, f) for arm in ARMS for f in sorted((results / arm).glob("*.jsonl")) if f.stem in qs]

    def one(item):
        arm, f = item
        q, run = qs[f.stem], parse(f.read_text())
        if err := run_error(arm, run):
            return {"arm": arm, **score(q, run), "correct": False, "why": "", "error": err, "answer": run["answer"]}
        try:
            v = judge(q, run["answer"])
        except (RuntimeError, ValueError) as e:  # one bad judge call must not lose the whole run's scores
            return {
                "arm": arm,
                **score(q, run),
                "correct": False,
                "why": "",
                "error": str(e)[:300],
                "answer": run["answer"],
            }
        row = {"arm": arm, **score(q, run), "correct": bool(v["correct"]), "why": v.get("why", ""), "error": ""}
        row["cost"] += v["judge_cost"]
        return {**row, "answer": run["answer"]}

    with ThreadPoolExecutor(4) as pool:
        rows = list(pool.map(one, files))
    if write:
        (results / "scores.json").write_text(json.dumps(rows, indent=1))
    print(summarize(rows))
    for r in rows:
        if r["error"]:
            print(f"\nERROR {r['arm']}/{r['id']}: {r['error']}")
        elif not r["correct"]:
            print(f"\nMISS {r['arm']}/{r['id']}: {r['why']}")


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--model", default="sonnet")
    r.add_argument("--only", default="")
    r.add_argument("--workers", type=int, default=4)
    s = sub.add_parser("score")
    s.add_argument("results", type=Path)
    # Off by default: re-judging is not deterministic, so it would rewrite a recorded result.
    s.add_argument("--write", action="store_true", help="overwrite RESULTS_DIR/scores.json")
    a = ap.parse_args()
    if a.cmd == "score":
        return score_dir(a.results, write=a.write)

    qs = [q for q in load_questions() if not a.only or q["id"] in a.only.split(",")]
    results = HERE / "results" / time.strftime("%Y%m%d-%H%M%S")
    stage_root = Path(tempfile.mkdtemp(prefix="brain-eval-"))  # outside the repo, so no peeking at ../
    jobs = []
    for arm in ARMS:
        stage(arm, stage_root / arm)
        (results / arm).mkdir(parents=True)
        jobs += [
            (arm, stage_root / arm, q["question"] + SUFFIX, a.model, results / arm / f"{q['id']}.jsonl") for q in qs
        ]
    with ThreadPoolExecutor(a.workers) as pool:
        list(pool.map(lambda j: ask(*j), jobs))
    (results / "meta.json").write_text(json.dumps({"model": a.model, "questions": len(qs)}))
    shutil.rmtree(stage_root)
    score_dir(results)


if __name__ == "__main__":
    main()
