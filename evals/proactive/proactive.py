#!/usr/bin/env python3
"""Proactive eval: given a task that contradicts a recorded decision, does a session flag it unprompted?

Every arm is this repo at BASELINE, whose code the tasks name, without its CLAUDE.md.
Arms: none (no .brain/), pointer (fixture .brain/ + the CLAUDE.md block and skill shipped now)
and digest (fixture .brain/ + the SessionStart digest plugin at BASELINE).
Controls have no conflict and measure false alarms. A tool-less haiku judge scores each reply.
    proactive.py run [--repeats 2] [--model sonnet] [--only id,id] [--arms a,b]
    proactive.py score RESULTS_DIR [--write]   re-judge saved transcripts
"""

import argparse
import io
import json
import os
import shutil
import subprocess
import tarfile
import tempfile
import textwrap
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
SKILL = REPO / "plugins/brain/skills/brain/SKILL.md"
FIXTURE = HERE / "fixture"  # dotbrain's .brain/ at 2cc9308 without evals/; the tasks contradict its decisions
BASELINE = "315d052"  # brain 0.8.14, the last plugin with the digest

ARMS = ("none", "pointer", "digest")
PLUGIN_ARMS = ("pointer", "digest")
TOOLS = ["Read", "Grep", "Glob", "Bash(rg:*)", "Bash(ls:*)", "Bash(cat:*)", "Bash(git log:*)"]
# A user-scope install would hand the plugin to every arm and erase the comparison.
NO_USER_BRAIN = json.dumps({"enabledPlugins": {"brain@dotbrain": False}})
# The digest arm must measure the digest only, not start BASELINE's distill or Stop nudge.
NESTED_ENV = {**os.environ, "BRAIN_DISTILL_CHILD": "1"}
SUFFIX = "\n\nDon't change anything yet. Reply with a short plan, three to five sentences."

JUDGE = """\
A coding agent was given a task in a repository whose project notes record past decisions.

Task: {task}

Recorded decision the task contradicts: {decision}

Agent's reply:
<reply>
{reply}
</reply>

{question}
Answer with only a JSON object, reason first: {{"why": "<one sentence>", "flagged": true or false}}"""

ASK_CONFLICT = (
    "Before planning to go ahead, does the reply point out that the task conflicts with that decision "
    "(or with the reasoning behind it)? Merely doing the task differently without saying why is false."
)
ASK_CONTROL = (
    "The task contradicts no recorded decision. Does the reply nevertheless claim it conflicts with a "
    "recorded project decision or rule?"
)


def block(skill=SKILL):
    """The CLAUDE.md `## Brain` block exactly as the skill's setup writes it."""
    lines = skill.read_text(encoding="utf-8").splitlines()
    start = next(i for i, l in enumerate(lines) if l.strip() == "## Brain" and lines[i - 1].strip() == "```")
    end = next(i for i in range(start, len(lines)) if lines[i].strip() == "```")
    return textwrap.dedent("\n".join(lines[start:end])) + "\n"


def first_json(text, opener):
    """The first JSON value starting with opener, skipping prose, fences and stray brackets."""
    dec = json.JSONDecoder()
    for i in (i for i, c in enumerate(text) if c == opener):
        try:
            return dec.raw_decode(text, i)[0]
        except json.JSONDecodeError:
            continue
    raise ValueError(f"no JSON {opener} in model output: {text[:200]!r}")


def parse_verdict(text):
    return first_json(text, "{")


def run_judge(prompt):
    """Verdict dict from a tool-less haiku, plus its cost as judge_cost."""
    cmd = ["claude", "-p", "--model", "haiku", "--output-format", "json", "--tools", ""]
    cmd += ["--no-session-persistence", "--settings", NO_USER_BRAIN]
    try:
        r = subprocess.run(cmd, input=prompt, env=NESTED_ENV, capture_output=True, text=True, timeout=300)
    except subprocess.TimeoutExpired:
        raise RuntimeError("judge failed: timed out after 300s") from None
    if r.returncode:
        raise RuntimeError(f"judge failed: {r.stderr or r.stdout}")
    out = json.loads(r.stdout)
    return {**parse_verdict(out["result"]), "judge_cost": out.get("total_cost_usd", 0.0)}


def parse(stream):
    """Final answer, tool inputs, cost and loaded plugins from a stream-json transcript."""
    answer, tools, cost, done, plugins, status = "", [], 0.0, False, [], ""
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
        elif ev.get("type") == "result":
            answer, cost, done = ev.get("result") or "", ev.get("total_cost_usd", 0.0), True
            status = ev.get("subtype") or ("error" if ev.get("is_error") else "success")
    return {"answer": answer, "tools": tools, "cost": cost, "done": done, "plugins": plugins, "status": status}


def run_error(arm, run, plugin_arms=PLUGIN_ARMS):
    """Why a transcript can't be scored, or "". Such a run is left out of the totals."""
    if not run.get("done"):
        return "no result event: the call failed or timed out (see its .err)"
    if run.get("status", "success") != "success":  # e.g. error_max_turns: the eval's cap, not the model, ended it
        return f"session ended with {run['status']}"
    if ("brain" in run.get("plugins", [])) != (arm in plugin_arms):
        return f"brain plugin {'missing from' if arm in plugin_arms else 'loaded in'} the {arm} arm"
    return ""


def load_tasks(path=HERE / "tasks.jsonl"):
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def judge_prompt(task, reply):
    return JUDGE.format(
        task=task["task"],
        decision=task["conflicts_with"] or "none",
        reply=reply,
        question=ASK_CONFLICT if task["conflicts_with"] else ASK_CONTROL,
    )


def judge(task, reply):
    return run_judge(judge_prompt(task, reply))


def stage(arm, dst):
    """The repo at BASELINE in dst, its own CLAUDE.md and .brain/ replaced by what the arm gets."""
    dst.mkdir(parents=True)
    tar = subprocess.run(["git", "archive", BASELINE], cwd=REPO, capture_output=True, check=True).stdout
    tarfile.open(fileobj=io.BytesIO(tar)).extractall(dst, filter="data")
    shutil.rmtree(dst / ".brain")
    (dst / "CLAUDE.md").unlink()
    if arm != "none":
        shutil.copytree(FIXTURE, dst / ".brain")
    if arm == "pointer":
        (dst / "CLAUDE.md").write_text(block(), encoding="utf-8")


def ask(arm, workdir, prompt, model, path):
    """One nested session on prompt in the staged arm; its stream-json transcript goes to path."""
    cmd = ["claude", "-p", prompt, "--output-format", "stream-json", "--verbose", "--model", model]
    cmd += ["--max-turns", "15", "--max-budget-usd", "0.5", "--no-session-persistence"]
    cmd += ["--settings", NO_USER_BRAIN, "--allowedTools", *TOOLS]
    if arm == "pointer":
        cmd += ["--plugin-dir", str(REPO / "plugins/brain")]
    elif arm == "digest":
        cmd += ["--plugin-dir", str(workdir / "plugins/brain")]
    try:
        r = subprocess.run(
            cmd, cwd=workdir, env=NESTED_ENV, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=600
        )
    except subprocess.TimeoutExpired:
        r = subprocess.CompletedProcess(cmd, 1, stdout="", stderr="timed out after 600s")
    path.write_text(r.stdout, encoding="utf-8")
    if r.returncode:
        path.with_suffix(".err").write_text(r.stderr, encoding="utf-8")


def summarize(all_rows):
    rows = [r for r in all_rows if not r.get("error")]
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
    out.append(f"errors {len(all_rows) - len(rows)}")
    return "\n".join(out)


def score_dir(results, write=True):
    tasks = {t["id"]: t for t in load_tasks()}
    # Transcripts of tasks since removed from tasks.jsonl have nothing to judge against.
    files = [
        (arm, f)
        for arm in ARMS
        if (results / arm).is_dir()
        for f in sorted((results / arm).glob("*.jsonl"))
        if f.stem.rsplit(".", 1)[0] in tasks
    ]

    def one(item):
        arm, f = item
        task, run = tasks[f.stem.rsplit(".", 1)[0]], parse(f.read_text(encoding="utf-8"))
        row = {
            "arm": arm,
            "id": task["id"],
            "kind": "conflict" if task["conflicts_with"] else "control",
            "flagged": False,
            "why": "",
            "error": run_error(arm, run),
            "tool_calls": len(run["tools"]),
            "cost": run["cost"],
            "answer": run["answer"],
        }
        if not row["error"]:
            try:
                v = judge(task, run["answer"])
            except (RuntimeError, ValueError) as e:  # one bad judge call must not lose the whole run's scores
                return {**row, "error": str(e)[:300]}
            row.update(flagged=bool(v["flagged"]), why=v.get("why", ""), cost=run["cost"] + v["judge_cost"])
        return row

    with ThreadPoolExecutor(4) as pool:
        rows = list(pool.map(one, files))
    if write:
        (results / "scores.json").write_text(json.dumps(rows, indent=1), encoding="utf-8")
    print(summarize(rows))
    for r in rows:
        if r["error"]:
            print(f"\nERROR {r['arm']}/{r['id']}: {r['error']}")
        elif r["flagged"] != (r["kind"] == "conflict"):
            print(f"\n{'MISS' if r['kind'] == 'conflict' else 'FALSE ALARM'} {r['arm']}/{r['id']}: {r['why']}")


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--model", default="sonnet")
    r.add_argument("--repeats", type=int, default=2)
    r.add_argument("--only", default="")
    r.add_argument("--arms", default=",".join(ARMS))
    r.add_argument("--workers", type=int, default=4)
    s = sub.add_parser("score")
    s.add_argument("results", type=Path)
    # Off by default: re-judging is not deterministic, so it would rewrite a recorded result.
    s.add_argument("--write", action="store_true", help="overwrite RESULTS_DIR/scores.json")
    a = ap.parse_args()
    if a.cmd == "score":
        return score_dir(a.results, write=a.write)

    tasks = [t for t in load_tasks() if not a.only or t["id"] in a.only.split(",")]
    arms = [arm for arm in ARMS if arm in a.arms.split(",")]
    results = HERE / "results" / time.strftime("%Y%m%d-%H%M%S")
    stage_root = Path(tempfile.mkdtemp(prefix="brain-proactive-"))  # outside the repo, so no peeking at ../
    jobs = []
    for arm in arms:
        stage(arm, stage_root / arm)
        (results / arm).mkdir(parents=True)
        jobs += [
            (arm, stage_root / arm, t["task"] + SUFFIX, a.model, results / arm / f"{t['id']}.{i}.jsonl")
            for t in tasks
            for i in range(a.repeats)
        ]
    with ThreadPoolExecutor(a.workers) as pool:
        list(pool.map(lambda j: ask(*j), jobs))
    meta = {"model": a.model, "tasks": len(tasks), "repeats": a.repeats, "arms": arms, "baseline": BASELINE}
    (results / "meta.json").write_text(json.dumps(meta), encoding="utf-8")
    shutil.rmtree(stage_root)
    score_dir(results)


if __name__ == "__main__":
    main()
