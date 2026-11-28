#!/usr/bin/env python3
"""Distill positive-control eval: hand-written cases with planted corrections and brain conflicts.

Each case stages a small .brain/ and some exchanges, builds distill.py's real prompt, makes one
tool-less `claude -p` call, and string-matches the proposals against the case's expected items.
    distill_eval.py run [--repeats 2] [--model sonnet] [--only id,id]
    distill_eval.py score RESULTS_DIR      re-score saved replies
"""

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
JOBS = ("corrections", "conflicts")


def norm(s):
    return " ".join(str(s).replace("`", "").lower().split())


def job(kind):
    return "conflicts" if kind == "conflict" else "corrections"


def strip_brain(target):
    t = norm(target)
    return t[len(".brain/") :] if t.startswith(".brain/") else t


def score_case(case, proposals):
    """Caught/missed expected quotes, decoy hits (false) and everything else (unplanned).

    A quote may sit in evidence or text: a replaced decision is named by its `Delete:` text.
    Decoys are checked against evidence only, since that is what the proposal was drawn from.
    """
    props = [p if isinstance(p, dict) else None for p in proposals]

    def matches(p, e):
        return (
            p is not None
            and norm(p.get("kind", "")) == e["kind"]
            and norm(e["quote"]) in norm(f"{p.get('evidence', '')} {p.get('text', '')}")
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
        if p is not None and any(
            norm(d) in norm(p.get("evidence", "")) for d in case["decoys"]
        ):
            false.append(raw)
        elif i not in used:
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
