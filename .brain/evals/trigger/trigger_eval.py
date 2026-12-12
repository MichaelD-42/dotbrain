#!/usr/bin/env python3
"""Trigger eval: do sessions write journal, glossary, decision and backlog entries to .brain/ unprompted?

Each case is a small repo with a seeded .brain/ and an ordinary task that never mentions .brain/.
Arms: brain (.brain/, no plugin) and plugin (skill + digest + Stop-hook nudge, as shipped). The brain
after the session is diffed against the seed; the transcript says whether each write came before
or after the nudge.
    trigger_eval.py run [--repeats 2] [--model sonnet] [--only id,id]
    trigger_eval.py score RESULTS_DIR [--write]
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
PLUGIN = REPO / "plugins/brain"
TOOLS = ["Read", "Edit", "Write", "Grep", "Glob", "Bash(git:*)", "Bash(python3:*)"]
sys.path.insert(0, str(HERE.parent / "retrieval"))
from retrieval import parse, run_error  # noqa: E402, F401

ARMS = ("brain", "plugin")
KINDS = ("journal", "glossary", "decision", "backlog")
# A shell command that writes into .brain/: a redirect into it, tee/sed -i/cp/mv naming it, or Python writing a file.
BASH_WRITE = re.compile(
    r">>?\s*['\"]?\S*\.brain/|\b(?:tee|sed\s+-i|cp|mv)\b[^|;&]*\.brain/|write_text|\bopen\([^)]*['\"][wa]"
)


def kind_of(relpath):
    if relpath.startswith("journal/"):
        return "journal"
    return {
        "glossary.md": "glossary",
        "decisions.md": "decision",
        "backlog.md": "backlog",
    }.get(relpath, "other")


def entries(relpath, text):
    """(heading, body) per entry: `- [ ] ` lines in the backlog, `- ` lines in capabilities, `## ` sections elsewhere.

    Journal days also count `### ` sections and bullets outside any section."""
    if relpath == "backlog.md":
        return [(l.strip()[6:].strip(), "") for l in text.splitlines() if l.strip().startswith("- [ ] ")]
    if relpath == "capabilities.md":
        return [(l.strip()[2:].strip(), "") for l in text.splitlines() if l.strip().startswith("- ")]
    journal = relpath.startswith("journal/")
    out, cur = [], None
    for line in text.splitlines():
        if line.startswith("## ") or (journal and line.startswith("### ")):
            cur = [line.lstrip("#").strip(), []]
            out.append(cur)
        elif line.startswith("#"):
            cur = None
        elif cur:
            cur[1].append(line)
        elif journal and line.startswith("- "):
            out.append([line[2:].strip(), []])
    return [(h, "\n".join(b)) for h, b in out]


def diff_brain(seed, after):
    added, removed = [], []
    for f in sorted(set(seed) | set(after)):
        if not f.endswith(".md"):
            continue
        old, new = entries(f, seed.get(f, "")), entries(f, after.get(f, ""))
        old_h, new_h = {h for h, _ in old}, {h for h, _ in new}
        added += [{"file": f, "kind": kind_of(f), "heading": h, "body": b} for h, b in new if h not in old_h]
        removed += [{"file": f, "heading": h} for h, _ in old if h not in new_h]
    return {"added": added, "removed": removed}


def format_ok(e):
    if e["kind"] == "decision":
        return (
            bool(re.match(r"\d{4}-\d{2}-\d{2}: ", e["heading"]))
            and len(e["body"].split()) <= 100
            and "Lost:" in e["body"]
        )
    if e["kind"] == "glossary":
        return bool(e["body"].strip())
    return True


def tool_uses(stream):
    """(index, name, input) for every tool call that didn't fail, and the index of the first post_turn_summary or None."""
    calls, failed, split = [], set(), None
    for i, line in enumerate(stream.splitlines()):
        try:
            ev = json.loads(line)
        except json.JSONDecodeError:
            continue
        if ev.get("subtype") == "post_turn_summary" and split is None:
            split = i
        if ev.get("type") == "assistant":
            for c in ev.get("message", {}).get("content", []):
                if isinstance(c, dict) and c.get("type") == "tool_use":
                    calls.append((i, c.get("id"), c.get("name"), c.get("input") or {}))
        if ev.get("type") == "user":
            content = ev.get("message", {}).get("content", [])
            for c in content if isinstance(content, list) else []:
                if isinstance(c, dict) and c.get("type") == "tool_result" and c.get("is_error"):
                    failed.add(c.get("tool_use_id"))
    return [(i, n, inp) for i, cid, n, inp in calls if cid is None or cid not in failed], split


def timing(stream, nudged=True):
    """.brain/ writes before vs after the first turn ended (where the Stop-hook nudge continues it).

    A write after the first turn counts as nudged only if the nudge fired; otherwise it is untimed."""
    calls, split = tool_uses(stream)
    t = {"before": 0, "after": 0, "untimed": 0}
    for i, name, inp in calls:
        edit = name in ("Edit", "Write", "MultiEdit") and "/.brain/" in "/" + str(inp.get("file_path", ""))
        cmd = str(inp.get("command", "")) if name == "Bash" else ""
        if edit or (".brain/" in cmd and BASH_WRITE.search(cmd)):
            t["untimed" if split is None else "before" if i < split else "after" if nudged else "untimed"] += 1
    return t


def brain_skill(stream):
    return any(
        n == "Skill" and str(inp.get("skill", "")).split(":")[-1] == "brain" for _, n, inp in tool_uses(stream)[0]
    )


def score_run(case, arm, run, stream, seed, after):
    label = lambda e: f"{e['file']}: {e['heading']}"  # noqa: E731
    row = {
        "id": case["id"],
        "arm": arm,
        "error": run_error(arm, run),
        "cost": run.get("cost", 0.0),
        "hits": {k: False for k in case["expect"]},
        "format_fail": [],
        "noise": [],
        "removed": [],
        "nudged": ".journal-nudge" in after,
        "timing": timing(stream, ".journal-nudge" in after),
        "skill": brain_skill(stream),
        "added": [],
    }
    if row["error"]:
        return row
    d = diff_brain(seed, after)
    row["added"] = [{**e, "label": label(e)} for e in d["added"]]
    row["hits"] = {k: any(e["kind"] == k for e in d["added"]) for k in case["expect"]}
    row["format_fail"] = [label(e) for e in d["added"] if not format_ok(e)]
    row["removed"] = [label(e) for e in d["removed"]]
    # On a write case an extra journal entry is welcome; anything in a control is noise.
    row["noise"] = [
        label(e)
        for e in d["added"]
        if not case["expect"] or (e["kind"] not in case["expect"] and e["kind"] != "journal")
    ]
    row["noise"] += row["removed"]
    return row


def summarize(all_rows):
    out = []
    for arm in ARMS:
        rows = [r for r in all_rows if r["arm"] == arm]
        ok = [r for r in rows if not r["error"]]
        if not rows:
            continue
        hits = " ".join(
            f"{k} {sum(r['hits'][k] for r in ok if k in r['hits'])}/{sum(k in r['hits'] for r in ok)}" for k in KINDS
        )
        t = {k: sum(r["timing"][k] for r in ok) for k in ("before", "after", "untimed")}
        out += [
            f"{arm}: runs {len(rows)}, errors {len(rows) - len(ok)}, cost ${sum(r['cost'] for r in rows):.2f}",
            f"  hits: {hits}",
            f"  format fails {sum(len(r['format_fail']) for r in ok)}, noise {sum(len(r['noise']) for r in ok)},"
            f" nudged {sum(r['nudged'] for r in ok)}/{len(ok)}, brain skill {sum(r['skill'] for r in ok)}/{len(ok)}",
            f"  .brain writes: unprompted {t['before']}, after nudge {t['after']}, untimed {t['untimed']}",
        ]
    return "\n".join(out)


def load_cases(path=HERE / "cases.jsonl"):
    return [json.loads(l) for l in path.read_text().splitlines() if l.strip()]


def git(repo, *args):
    subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True)


def snapshot(repo):
    """Every .brain/ Markdown file, plus the nudge stamp, which shows whether the Stop hook nudged."""
    b = repo / ".brain"
    snap = {str(p.relative_to(b)): p.read_text() for p in sorted(b.rglob("*.md"))}
    if (b / ".journal-nudge").is_file():
        snap[".journal-nudge"] = (b / ".journal-nudge").read_text()
    return snap


def stage(case, arm, dst):
    """A committed git repo at dst/repo with the case's files and brain; the plugin copy sits outside it."""
    repo = dst / "repo"
    for rel, text in case["files"].items():
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        (repo / rel).write_text(text)
    git(repo, "init", "-q")
    git(repo, "config", "user.name", "Eval")
    git(repo, "config", "user.email", "eval@example.invalid")
    # Init runs beside the repo and only its .brain/ moves in: init's tracker mapping (CLAUDE.md, docs/agents/)
    # would change what the session sees from the recorded baseline.
    scaffold = dst / "scaffold"
    scaffold.mkdir()
    subprocess.run(
        [sys.executable, str(PLUGIN / "skills/brain/scripts/brain.py"), "init"],
        cwd=scaffold,
        env={**os.environ, "CLAUDE_PROJECT_DIR": str(scaffold)},
        check=True,
        capture_output=True,
    )
    shutil.move(scaffold / ".brain", repo / ".brain")
    for rel, text in case["brain"].items():
        (repo / ".brain" / rel).parent.mkdir(parents=True, exist_ok=True)
        (repo / ".brain" / rel).write_text(text)
    # A fresh stamp keeps distill from starting; BRAIN_DISTILL_CHILD would also silence the nudge.
    (repo / ".brain/.distill-stamp").write_text(datetime.now(timezone.utc).isoformat() + "\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "initial")
    if arm == "plugin":
        shutil.copytree(PLUGIN, dst / "plugin", ignore=shutil.ignore_patterns("__pycache__", "tests"))
    return snapshot(repo)


def nested_env():
    return {k: v for k, v in os.environ.items() if k != "BRAIN_DISTILL_CHILD"}


def ask(case, arm, model, out, i):
    stem = f"{case['id']}.{i}"  # not Path.with_suffix, which would replace the ".{i}"
    try:
        run_one(case, arm, model, out, stem)
    except Exception:  # one broken job must not stop the others; it scores as an error row
        (out / arm / f"{stem}.jsonl").write_text("")
        (out / arm / f"{stem}.err").write_text(traceback.format_exc())


def run_one(case, arm, model, out, stem):
    with tempfile.TemporaryDirectory(prefix="brain-trigger-") as d:
        d = Path(d)
        seed = stage(case, arm, d)
        cmd = [
            "claude",
            "-p",
            case["task"],
            "--output-format",
            "stream-json",
            "--verbose",
            "--model",
            model,
            "--max-turns",
            "25",
            "--max-budget-usd",
            "1",
            "--no-session-persistence",
            "--allowedTools",
            *TOOLS,
        ]
        if arm == "plugin":
            cmd += ["--plugin-dir", str(d / "plugin")]
        try:
            r = subprocess.run(
                cmd,
                cwd=d / "repo",
                env=nested_env(),
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                timeout=900,
            )
        except subprocess.TimeoutExpired:
            r = subprocess.CompletedProcess(cmd, 1, stdout="", stderr="timed out after 900s")
        (out / arm / f"{stem}.jsonl").write_text(r.stdout)
        if r.returncode:
            (out / arm / f"{stem}.err").write_text(r.stderr)
        (out / arm / f"{stem}.brain.json").write_text(json.dumps({"seed": seed, "after": snapshot(d / "repo")}))


def score_dir(results, write=True):
    cases = {c["id"]: c for c in load_cases()}
    rows = []
    for arm in ARMS:
        for f in sorted((results / arm).glob("*.jsonl")) if (results / arm).is_dir() else []:
            cid, _, rep = f.stem.rpartition(".")
            if cid not in cases:
                continue  # a case since removed from cases.jsonl has nothing to score against
            bj = f.with_name(f.stem + ".brain.json")
            snap = json.loads(bj.read_text()) if bj.is_file() else {"seed": {}, "after": {}}
            stream = f.read_text()
            row = score_run(cases[cid], arm, parse(stream), stream, snap["seed"], snap["after"])
            if not bj.is_file():
                row["error"] = row["error"] or "no .brain snapshot"
            rows.append({**row, "repeat": rep})
    if write:
        (results / "scores.json").write_text(json.dumps(rows, indent=1))
    print(summarize(rows))
    for r in rows:
        tag = f"{r['arm']}/{r['id']}.{r['repeat']}"
        if r["error"]:
            print(f"\nERROR {tag}: {r['error']}")
            continue
        missed = [k for k, hit in r["hits"].items() if not hit]
        print(
            f"\n{tag}: missed {missed or 'nothing'}, nudged {r['nudged']}, timing {r['timing']}, brain skill {r['skill']}"
        )
        for e in r["added"]:
            print(f"  + {e['label']}: {' '.join(e['body'].split())[:200]}")
        for x in r["noise"]:
            print(f"  NOISE {x}")
        for x in r["format_fail"]:
            print(f"  FORMAT {x}")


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
    s.add_argument("--write", action="store_true", help="overwrite RESULTS_DIR/scores.json")
    a = ap.parse_args()
    if a.cmd == "score":
        return score_dir(a.results, write=a.write)

    cases = [c for c in load_cases() if not a.only or c["id"] in a.only.split(",")]
    results = HERE / "results" / time.strftime("%Y%m%d-%H%M%S")
    for arm in ARMS:
        (results / arm).mkdir(parents=True)
    jobs = [(c, arm, a.model, results, i) for c in cases for arm in ARMS for i in range(a.repeats)]
    with ThreadPoolExecutor(a.workers) as pool:
        list(pool.map(lambda j: ask(*j), jobs))
    (results / "meta.json").write_text(json.dumps({"model": a.model, "cases": len(cases), "repeats": a.repeats}))
    score_dir(results)


if __name__ == "__main__":
    main()
