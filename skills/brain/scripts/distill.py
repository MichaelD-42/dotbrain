#!/usr/bin/env python3
"""Draft .brain/ additions from the user's corrections in recent session transcripts.

    distill.py [--days 7] [--model sonnet] [--dry-run]

Reads ~/.claude/projects/*/*.jsonl, keeps the user's own prompts made inside this repo,
pairs each with the reply it answered, and asks a tool-less `claude -p` which ones are
corrections, preferences or quality bars worth keeping. Writes them to
.brain/proposals/<date>.md for review; never edits the brain itself.
"""

import argparse
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from brain import headings, lines  # noqa: E402

REPLY_TAIL = 1200  # corrections answer the end of a reply, rarely the start
# shortcut: a busier week than this keeps only the most recent exchanges; chunk if that starts to bite.
MAX_CHARS = 150_000

PROMPT = """\
You maintain a software project's `.brain/` directory: durable project knowledge that a fresh \
Claude session reads. Below are exchanges from recent sessions in this project. Each shows the \
end of Claude's reply and the user's next message.

Find messages where the user corrected, redirected or overrode Claude, or stated a standing \
preference or quality bar. Propose one addition for each that will matter again beyond that one task:
- rubric: a criterion for a kind of output (report, ADR, code change, eval, docs). Target \
`rubrics/<artifact>.md`. Text is one `- [ ] criterion` line, checkable by reading the output; \
if you cannot say what a failure looks like, skip it.
- glossary: a term the user uses with a project-specific meaning. Target `glossary.md`. Text is \
`## Term` and one or two sentences.
- decision: a choice the user made, with why. Target `decisions.md`. Text is `## YYYY-MM-DD: choice` \
and one paragraph.
- backlog: work the user deferred. Target `backlog.md`. Text is one `- [ ] item` line.
- user-memory: a preference about how Claude works in general (tone, formatting, workflow), \
not about this project. Target `user-memory`. Listed so it is not lost; it does not belong in `.brain/`.

Skip one-off task instructions, approvals ("commit it", "go ahead"), plain questions, and anything \
the existing brain below already says. An empty result is normal.

Return only a JSON array, no prose: \
[{{"kind": ..., "target": ..., "text": ..., "evidence": "<the user's words, quoted exactly>", \
"session": ..., "timestamp": ...}}]

## Existing brain

{existing}

## Exchanges

{exchanges}
"""


def parse_ts(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def inside(cwd, root):
    return cwd == root or cwd.startswith(root + os.sep)


def exchanges(projects, root, since):
    """Yield the user's own prompts made inside root since `since`, each with the reply before it."""
    root, seen = str(root), set()
    for path in sorted(projects.glob("*/*.jsonl")):
        if datetime.fromtimestamp(path.stat().st_mtime, timezone.utc) < since:
            continue
        last_reply = ""
        for line in path.read_text().splitlines():
            try:
                e = json.loads(line)
            except json.JSONDecodeError:
                continue
            if e.get("isSidechain"):
                continue
            content = (
                e.get("message", {}).get("content")
                if isinstance(e.get("message"), dict)
                else None
            )
            if e.get("type") == "assistant" and isinstance(content, list):
                text = "\n".join(
                    c["text"]
                    for c in content
                    if c.get("type") == "text" and c.get("text")
                )
                last_reply = text or last_reply
            elif (
                e.get("type") == "user"
                and isinstance(content, str)
                and (e.get("origin") or {}).get("kind") == "human"
                and inside(e.get("cwd", ""), root)
                and parse_ts(e["timestamp"]) >= since
                # forked sessions copy their parent's entries
                and (key := e.get("uuid") or (e["timestamp"], content)) not in seen
            ):
                seen.add(key)
                yield {
                    "session": e.get("sessionId", path.stem),
                    "timestamp": e["timestamp"],
                    "reply": last_reply[-REPLY_TAIL:],
                    "prompt": content,
                }


def existing(b):
    parts = []
    for p in sorted((b / "rubrics").glob("*.md")) + sorted(
        (b / "proposals").glob("*.md")
    ):
        parts.append(f"### {p.relative_to(b)}\n{p.read_text()}")
    parts.append("### glossary terms\n" + ", ".join(headings(b / "glossary.md")))
    parts.append("### decisions\n" + "\n".join(headings(b / "decisions.md")))
    parts.append(
        "### open backlog\n"
        + "\n".join(l for l in lines(b / "backlog.md") if l.startswith("- [ ]"))
    )
    return "\n\n".join(parts)


def render_exchanges(xs):
    blocks = [
        f"--- session {x['session']} at {x['timestamp']}\nClaude (end of reply):\n{x['reply'] or '(none)'}\n\nUser:\n{x['prompt']}"
        for x in xs
    ]
    kept, size = [], 0
    for block in reversed(blocks):
        size += len(block)
        if size > MAX_CHARS:
            break
        kept.append(block)
    return "\n\n".join(reversed(kept)), len(blocks) - len(kept)


def parse_proposals(text):
    m = re.search(r"\[.*\]", text, re.S)
    if not m:
        raise ValueError(f"no JSON array in model output: {text[:200]!r}")
    return json.loads(m.group(0))


def write_proposals(root, proposals, date):
    d = root / ".brain" / "proposals"
    d.mkdir(parents=True, exist_ok=True)
    path, n = d / f"{date}.md", 2
    while path.exists():  # never clobber a file that may be mid-review
        path, n = d / f"{date}-{n}.md", n + 1
    out = [
        f"# Proposals {date}",
        "",
        "<!-- Drafted by distill.py from session transcripts. Review with the user, apply the accepted "
        "ones with the brain skill, then delete this file. -->",
    ]
    for i, p in enumerate(proposals, 1):
        out += [
            "",
            f"### {i}. {p['kind']} → {p['target']}",
            "",
            p["text"].strip(),
            "",
            f"> {p['evidence'].strip()}",
            f"— session {p.get('session', '?')}, {p.get('timestamp', '?')}",
        ]
    path.write_text("\n".join(out) + "\n")
    return path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=7)
    ap.add_argument("--since", help="ISO timestamp; overrides --days (the SessionStart hook passes the last stamp)")
    ap.add_argument("--model", default="sonnet")
    ap.add_argument(
        "--dry-run",
        action="store_true",
        help="print the prompt instead of calling the model",
    )
    ap.add_argument("--projects", type=Path, default=Path.home() / ".claude/projects")
    a = ap.parse_args()

    root = Path(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()).resolve()
    if not (root / ".brain").is_dir():
        sys.exit(f"no .brain/ in {root}")
    since = datetime.fromisoformat(a.since) if a.since else datetime.now(timezone.utc) - timedelta(days=a.days)
    xs = list(exchanges(a.projects, root, since))
    if not xs:
        return f"no prompts in {root} since {since:%Y-%m-%d %H:%M}"
    block, dropped = render_exchanges(xs)
    prompt = PROMPT.format(existing=existing(root / ".brain"), exchanges=block)
    note = f"{len(xs)} prompts" + (
        f", {dropped} oldest dropped for size" if dropped else ""
    )
    if a.dry_run:
        print(prompt)
        return f"{note}, {len(prompt)} chars"

    r = subprocess.run(
        [
            "claude",
            "-p",
            "--model",
            a.model,
            "--output-format",
            "json",
            "--tools",
            "",
            "--no-session-persistence",
        ],  # no transcript, so the next run doesn't distill this one
        input=prompt,
        capture_output=True,
        text=True,
        timeout=900,
    )
    if r.returncode:
        sys.exit(f"claude -p failed: {r.stderr or r.stdout}")
    proposals = parse_proposals(json.loads(r.stdout)["result"])
    if not proposals:
        return f"{note}; nothing to propose"
    path = write_proposals(root, proposals, datetime.now().strftime("%Y-%m-%d"))
    n = len(proposals)
    return f"{note}; {n} proposal{'s' * (n != 1)} in {path.relative_to(root)}"


def record(status, msg):
    """One status line the digest reads, so a failing background run doesn't go unnoticed."""
    brain = Path(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()) / ".brain"
    if brain.is_dir():
        line = " ".join(f"{status} {datetime.now():%Y-%m-%d %H:%M} {msg}".split())[:300]
        (brain / ".distill-status").write_text(line + "\n")


if __name__ == "__main__":
    try:
        msg = main()
    except SystemExit as e:
        if e.code not in (0, None):
            record("error", str(e.code))
        raise
    except Exception as e:
        record("error", f"{type(e).__name__}: {e}")
        raise
    print(msg)
    record("ok", msg)
