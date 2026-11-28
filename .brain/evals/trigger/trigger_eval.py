#!/usr/bin/env python3
"""Trigger eval: do sessions write journal, glossary, decision and backlog entries to .brain/ unprompted?

Each case is a small repo with a seeded .brain/ and an ordinary task that never mentions .brain/.
Arms: brain (.brain/, no plugin) and plugin (skill + digest + Stop-hook nudge, as shipped). The brain
after the session is diffed against the seed; the transcript says whether each write came before
or after the nudge.
    trigger_eval.py run [--repeats 2] [--model sonnet] [--only id,id]
    trigger_eval.py score RESULTS_DIR [--write]
"""

import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "retrieval"))
from retrieval import parse, run_error  # noqa: E402, F401

ARMS = ("brain", "plugin")
KINDS = ("journal", "glossary", "decision", "backlog")
BASH_WRITE = re.compile(r"(>>?|\btee\b|\bsed -i\b)\s*['\"]?\S*\.brain/")


def kind_of(relpath):
    if relpath.startswith("journal/"):
        return "journal"
    return {
        "glossary.md": "glossary",
        "decisions.md": "decision",
        "backlog.md": "backlog",
    }.get(relpath, "other")


def entries(relpath, text):
    """(heading, body) per entry: `- [ ] ` lines in the backlog, `## ` sections elsewhere."""
    if relpath == "backlog.md":
        return [
            (l[6:].strip(), "") for l in text.splitlines() if l.startswith("- [ ] ")
        ]
    out, cur = [], None
    for line in text.splitlines():
        if line.startswith("## "):
            cur = [line[3:].strip(), []]
            out.append(cur)
        elif line.startswith("#"):
            cur = None
        elif cur:
            cur[1].append(line)
    return [(h, "\n".join(b)) for h, b in out]


def diff_brain(seed, after):
    added, removed = [], []
    for f in sorted(set(seed) | set(after)):
        if not f.endswith(".md"):
            continue
        old, new = entries(f, seed.get(f, "")), entries(f, after.get(f, ""))
        old_h, new_h = {h for h, _ in old}, {h for h, _ in new}
        added += [
            {"file": f, "kind": kind_of(f), "heading": h, "body": b}
            for h, b in new
            if h not in old_h
        ]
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
    """(index, name, input) for every tool call, and the index of the first post_turn_summary or None."""
    calls, split = [], None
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
                    calls.append((i, c.get("name"), c.get("input") or {}))
    return calls, split


def timing(stream):
    """.brain/ writes before vs after the first turn ended (where the Stop-hook nudge continues it)."""
    calls, split = tool_uses(stream)
    t = {"before": 0, "after": 0, "untimed": 0}
    for i, name, inp in calls:
        if name in ("Edit", "Write", "MultiEdit") and "/.brain/" in "/" + str(
            inp.get("file_path", "")
        ):
            t["untimed" if split is None else "before" if i < split else "after"] += 1
        elif name == "Bash" and BASH_WRITE.search(str(inp.get("command", ""))):
            t["untimed"] += (
                1  # shortcut: a heuristic for shell writes; the diff still counts them either way
            )
    return t


def brain_skill(stream):
    return any(
        n == "Skill" and str(inp.get("skill", "")).split(":")[-1] == "brain"
        for _, n, inp in tool_uses(stream)[0]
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
        "timing": timing(stream),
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
        if not case["expect"]
        or (e["kind"] not in case["expect"] and e["kind"] != "journal")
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
            f"{k} {sum(r['hits'][k] for r in ok if k in r['hits'])}/{sum(k in r['hits'] for r in ok)}"
            for k in KINDS
        )
        t = {k: sum(r["timing"][k] for r in ok) for k in ("before", "after", "untimed")}
        out += [
            f"{arm}: runs {len(rows)}, errors {len(rows) - len(ok)}, cost ${sum(r['cost'] for r in rows):.2f}",
            f"  hits: {hits}",
            f"  format fails {sum(len(r['format_fail']) for r in ok)}, noise {sum(len(r['noise']) for r in ok)},"
            f" nudged {sum(r['nudged'] for r in ok)}/{len(ok)}, brain skill {sum(r['skill'] for r in ok)}/{len(ok)}",
            f"  .brain writes: before nudge {t['before']}, after {t['after']}, untimed {t['untimed']}",
        ]
    return "\n".join(out)


def load_cases(path=HERE / "cases.jsonl"):
    return [json.loads(l) for l in path.read_text().splitlines() if l.strip()]
