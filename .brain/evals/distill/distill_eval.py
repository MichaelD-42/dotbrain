#!/usr/bin/env python3
"""Distill positive-control eval: hand-written cases with planted corrections and brain conflicts.

Each case stages a small .brain/ and some exchanges, builds distill.py's real prompt, makes one
tool-less `claude -p` call, and string-matches the proposals against the case's expected items.
    distill_eval.py run [--repeats 2] [--model sonnet] [--only id,id]
    distill_eval.py score RESULTS_DIR      re-score saved replies
"""

import argparse
import json
import re
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "retrieval"))
sys.path.insert(0, str(HERE.parents[2] / "plugins/brain/skills/brain/scripts"))
from distill import PROMPT, existing, parse_proposals, render_exchanges  # noqa: E402
from retrieval import NESTED_ENV  # noqa: E402

JOBS = ("corrections", "conflicts")


CURLY = str.maketrans({"\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"', "`": None})


def norm(s):
    return " ".join(str(s).translate(CURLY).lower().split())


def contains(hay, quote):
    """Quote in hay, also when hay elides the quote's middle with an ellipsis (2+ words kept each side)."""
    hay, w = norm(hay), norm(quote).split()
    if " ".join(w) in hay:
        return True
    segs = re.split(r"\s*(?:\u2026|\.\.\.)\s*", hay)
    return any(
        a.endswith(" ".join(w[:i])) and b.startswith(" ".join(w[j:]))
        for a, b in zip(segs, segs[1:])
        for i in range(2, len(w) - 1)
        for j in range(i, len(w) - 1)
    )


def job(kind):
    return "conflicts" if kind == "conflict" else "corrections"


def strip_brain(target):
    return re.sub(r"^(?:\.?/)*(?:\.brain/)?", "", norm(target))


def score_case(case, proposals):
    """Caught/missed expected quotes, decoy hits (false) and everything else (unplanned).

    A quote may sit in evidence or text: a replaced decision is named by its `Delete:` text.
    `"field": "text"` restricts it to text, to check which side of a contradiction gets deleted.
    Decoys are checked against evidence only, since that is what the proposal was drawn from,
    and a proposal that caught something is never false.
    """
    props = [p if isinstance(p, dict) else None for p in proposals]

    def matches(p, e):
        return (
            p is not None
            and re.sub(r"[ _]", "-", norm(p.get("kind", ""))) == e["kind"]
            and contains(
                p.get("text", "") if e.get("field") == "text" else f"{p.get('evidence', '')} | {p.get('text', '')}",
                e["quote"],
            )
            and (
                "target" not in e
                or strip_brain(p.get("target", "")) == strip_brain(e["target"])
            )
        )

    caught, missed, used = [], [], set()
    for e in case["expect"]:
        hits = [i for i, p in enumerate(props) if matches(p, e)]
        (caught if hits else missed).append(e["quote"])
        used.update(hits)
    false, unplanned = [], []
    for i, (raw, p) in enumerate(zip(proposals, props)):
        if i in used:
            continue
        if p is not None and any(contains(p.get("evidence", ""), d) for d in case["decoys"]):
            false.append(raw)
        else:
            unplanned.append(raw)
    planted = {j: sum(job(e["kind"]) == j for e in case["expect"]) for j in JOBS}
    hits = {
        j: sum(job(e["kind"]) == j for e in case["expect"] if e["quote"] in caught)
        for j in JOBS
    }
    return {
        "caught": caught,
        "missed": missed,
        "false": false,
        "unplanned": unplanned,
        "planted": planted,
        "hits": hits,
    }


def summarize(rows):
    ok = [r for r in rows if not r.get("error")]
    out = [f"{'job':12} {'planted':>8} {'caught':>7} {'false':>6} {'unplanned':>10}"]
    for j in JOBS:
        out.append(
            f"{j:12} {sum(r['planted'][j] for r in ok):8} {sum(r['hits'][j] for r in ok):7}"
            f" {'':>6} {'':>10}"
        )
    out.append(
        f"{'all':12} {'':>8} {'':>7} {sum(len(r['false']) for r in ok):6} {sum(len(r['unplanned']) for r in ok):10}"
    )
    out.append(
        f"runs {len(rows)}, errors {len(rows) - len(ok)}, cost ${sum(r.get('cost', 0.0) for r in rows):.2f}"
    )
    return "\n".join(out)


def load_cases(path=HERE / "cases.jsonl"):
    return [json.loads(l) for l in path.read_text().splitlines() if l.strip()]


def build_prompt(case, root):
    """distill.py's own prompt for this case's brain and exchanges, staged under root/.brain."""
    b = root / ".brain"
    for rel, text in case["brain"].items():
        (b / rel).parent.mkdir(parents=True, exist_ok=True)
        (b / rel).write_text(text)
    xs = [
        {"session": f"s{i}", "timestamp": f"2026-11-27T10:{i:02}:00Z", **x}
        for i, x in enumerate(case["exchanges"])
    ]
    block = render_exchanges(xs)[0] if xs else "(no new prompts)"
    return PROMPT.format(existing=existing(b), exchanges=block)


def ask(case, model, path):
    # Run inside the staged repo, as distill does in its own: a SessionStart digest then shows the case's brain.
    with tempfile.TemporaryDirectory(prefix="brain-distill-eval-") as d:
        try:
            r = subprocess.run(  # same flags distill.py uses for its own call
                [
                    "claude",
                    "-p",
                    "--model",
                    model,
                    "--output-format",
                    "json",
                    "--tools",
                    "",
                    "--no-session-persistence",
                ],
                input=build_prompt(case, Path(d)),
                cwd=d,
                env=NESTED_ENV,
                capture_output=True,
                text=True,
                timeout=900,
            )
        except subprocess.TimeoutExpired:
            r = subprocess.CompletedProcess(
                [], 1, stdout="", stderr="timed out after 900s"
            )
    # An empty .json still scores as an error row, so a failed call is never silently left out.
    path.write_text(r.stdout)
    if r.returncode:
        path.with_suffix(".err").write_text(r.stderr)


def score_dir(results, write=True):
    cases = {c["id"]: c for c in load_cases()}
    rows = []
    for f in sorted(results.glob("*.json")):
        cid, _, rep = f.stem.rpartition(".")
        if f.name in ("meta.json", "scores.json") or cid not in cases:
            continue  # a case since removed from cases.jsonl has nothing to score against
        row = {"id": cid, "repeat": rep, "error": "", "cost": 0.0}
        try:
            out = json.loads(f.read_text())
            row["cost"] = out.get("total_cost_usd", 0.0)
            if out.get("is_error"):
                raise ValueError(f"claude -p reported an error: {out.get('result')}")
            proposals = parse_proposals(out.get("result") or "")
            if not isinstance(proposals, list):
                raise ValueError("model output is not a JSON array")
            row.update(score_case(cases[cid], proposals))
        except (ValueError, AttributeError) as e:  # JSONDecodeError is a ValueError
            row.update(
                error=f"{type(e).__name__}: {e}"[:300],
                planted={j: 0 for j in JOBS},
                hits={j: 0 for j in JOBS},
                caught=[],
                missed=[],
                false=[],
                unplanned=[],
            )
        rows.append(row)
    if write:
        (results / "scores.json").write_text(json.dumps(rows, indent=1))
    print(summarize(rows))
    for r in rows:
        tag = f"{r['id']}.{r['repeat']}"
        if r["error"]:
            print(f"\nERROR {tag}: {r['error']}")
        for q in r["missed"]:
            print(f"\nMISS {tag}: {q}")
        for p in r["false"]:
            print(f"\nFALSE {tag}: {json.dumps(p)[:300]}")
        for p in r["unplanned"]:
            print(f"\nUNPLANNED {tag}: {json.dumps(p)[:300]}")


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
    # Off by default: re-scoring after cases.jsonl changed would rewrite a recorded result.
    s.add_argument("--write", action="store_true", help="overwrite RESULTS_DIR/scores.json")
    a = ap.parse_args()
    if a.cmd == "score":
        return score_dir(a.results, write=a.write)

    cases = [c for c in load_cases() if not a.only or c["id"] in a.only.split(",")]
    results = HERE / "results" / time.strftime("%Y%m%d-%H%M%S")
    results.mkdir(parents=True)
    jobs = [
        (c, a.model, results / f"{c['id']}.{i}.json")
        for c in cases
        for i in range(a.repeats)
    ]
    with ThreadPoolExecutor(a.workers) as pool:
        list(pool.map(lambda j: ask(*j), jobs))
    (results / "meta.json").write_text(
        json.dumps({"model": a.model, "cases": len(cases), "repeats": a.repeats})
    )
    score_dir(results)


if __name__ == "__main__":
    main()
