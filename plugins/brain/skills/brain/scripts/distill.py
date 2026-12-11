#!/usr/bin/env python3
"""Draft .brain/ additions from the user's corrections in recent session transcripts.

    distill.py [--days 7] [--model sonnet] [--dry-run]

Reads ~/.claude/projects/*/*.jsonl, keeps the user's own prompts made inside this repo,
pairs each with the reply it answered, and asks a tool-less `claude -p` which ones are
corrections, preferences or quality bars worth keeping. Writes them to
.brain/proposals/<date>.md for review; never edits the brain itself.
"""

import argparse
import functools
import json
import os
import shutil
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
Claude session reads. You have two jobs.

1. Below are exchanges from recent sessions in this project. Each shows the end of Claude's reply and \
the user's next message. Find messages where the user corrected, redirected or overrode Claude, or \
stated a standing preference or quality bar, and propose one addition for each that will matter again \
beyond that one task:
- rubric: a criterion for a kind of output (report, code change, eval, docs). Target \
`rubrics/<artifact>.md`. Text is one `- [ ] criterion` line, checkable by reading the output; \
if you cannot say what a failure looks like, skip it.
- glossary: a term the user uses with a project-specific meaning. Target `glossary.md`. Text is \
`## Term` and one or two sentences.
- decision: a choice the user made, with why. Target `decisions.md`. Text is `## YYYY-MM-DD: choice` \
and one paragraph of at most 80 words: why, then `Lost:`. If it replaces an existing decision, start the paragraph \
with `Replaces: <old heading>` and add a conflict proposal deleting the old one.
- backlog: work the user deferred. Target `backlog.md`. Text is one `- [ ] item` line.
- user-memory: a preference about how Claude works in general (tone, formatting, workflow), \
not about this project. Target `user-memory`. Listed so it is not lost; it does not belong in `.brain/`.
Skip one-off task instructions, approvals ("commit it", "go ahead"), plain questions, and anything \
the existing brain already says.

2. Check the existing brain itself for consistency and propose kind "conflict" for each problem:
- two decisions that contradict each other (the older one should be deleted);
- a decision longer than about 80 words, or describing how something was built rather than what was chosen and why;
- an open backlog item that the decisions, journal or capabilities show is done, dropped or no longer applies;
- a decision that the journal or a later decision shows no longer applies, because what it governs was removed \
or replaced, even when no other decision contradicts it;
- a glossary term defined twice, or used elsewhere against its definition;
- a rubric criterion that contradicts a decision or another criterion;
- a principle that contradicts a decision.
Target the file to change. Text is the exact edit: for a replaced or obsolete decision, \
`Delete: <old heading>`; for a stale backlog item, the line to delete; otherwise the corrected entry. Evidence quotes both conflicting entries.

An empty result is normal for both jobs. Return only a JSON array, no prose: \
[{{"kind": ..., "target": ..., "text": ..., "evidence": "<exact quote>", "session": ..., "timestamp": ...}}] \
(session and timestamp are empty for conflicts).

## Existing brain

{existing}

## Exchanges

{exchanges}
"""


def parse_ts(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


@functools.cache
def canonical(path):
    # One spelling per directory: symlinks, Windows 8.3 short names, case and "/" against "\\" all differ otherwise.
    return os.path.normcase(os.path.realpath(path)) if path else ""


def inside(cwd, root):
    cwd, root = canonical(cwd), canonical(root)
    return bool(cwd) and (cwd == root or cwd.startswith(root.rstrip(os.sep) + os.sep))


def exchanges(projects, root, since):
    """Yield the user's own prompts made inside root since `since`, each with the reply before it."""
    root, seen = str(root), set()
    for path in sorted(projects.glob("*/*.jsonl")):
        if datetime.fromtimestamp(path.stat().st_mtime, timezone.utc) < since:
            continue
        last_reply = ""
        for line in path.read_text(encoding="utf-8").splitlines():
            try:
                e = json.loads(line)
            except json.JSONDecodeError:
                continue
            if e.get("isSidechain"):
                continue
            content = e.get("message", {}).get("content") if isinstance(e.get("message"), dict) else None
            if e.get("type") == "assistant" and isinstance(content, list):
                text = "\n".join(c["text"] for c in content if c.get("type") == "text" and c.get("text"))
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
    """Full text, not headings: spotting a contradiction needs the entries' bodies."""
    files = [b / n for n in ("decisions.md", "glossary.md", "backlog.md", "capabilities.md", "principles.md")]
    files += sorted((b / "journal").glob("*.md"))[-2:]  # recent work shows which backlog items are done
    files += sorted((b / "rubrics").glob("*.md")) + sorted((b / "proposals").glob("*.md"))
    # shortcut: whole files fit while the brain is small; batch by file if the prompt outgrows MAX_CHARS.
    return "\n\n".join(f"### {p.relative_to(b)}\n{p.read_text(encoding='utf-8')}" for p in files if p.is_file())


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


def first_json(text, opener, ok=lambda v: True):
    """The first JSON value starting with opener that ok accepts, skipping prose, fences and stray brackets."""
    dec = json.JSONDecoder()
    for i in (i for i, c in enumerate(text) if c == opener):
        try:
            v = dec.raw_decode(text, i)[0]
        except json.JSONDecodeError:
            continue
        if ok(v):
            return v
    raise ValueError(f"no JSON {opener} in model output: {text[:200]!r}")


def parse_proposals(text):
    ok = lambda v: all(isinstance(p, dict) for p in v)  # noqa: E731
    try:  # a "[]" in prose must not hide the real array after it
        return first_json(text, "[", lambda v: v and ok(v))
    except ValueError:
        return first_json(text, "[", ok)


def claude_cmd(model):
    """A tool-less `claude -p` that leaves no transcript, so the next run doesn't distill this one."""
    # which() honours PATHEXT, so a claude.cmd launcher on Windows is found too.
    return [
        shutil.which("claude") or "claude",
        "-p",
        "--model",
        model,
        "--output-format",
        "json",
        "--tools",
        "",
        "--no-session-persistence",
    ]


def write_proposals(root, proposals, date):
    d = root / ".brain" / "proposals"
    d.mkdir(parents=True, exist_ok=True)
    out = [
        f"# Proposals {date}",
        "",
        "<!-- Drafted by distill.py from session transcripts. Review with the user, apply the accepted "
        "ones with the brain skill, then delete this file. -->",
    ]
    for i, p in enumerate(proposals, 1):
        out += [
            "",
            # .get: one proposal missing a field must not cost the whole paid run
            f"### {i}. {p.get('kind', '?')} → {p.get('target', '?')}",
            "",
            str(p.get("text", "")).strip(),
            "",
            f"> {str(p.get('evidence', '')).strip()}",
        ]
        if p.get("session"):  # conflicts come from the brain itself, not a session
            out.append(f"— session {p['session']}, {p.get('timestamp', '?')}")
    path, n = d / f"{date}.md", 2
    while True:  # "x" fails on an existing file, even one another run created a moment ago: never clobber
        try:
            with open(path, "x", encoding="utf-8") as f:
                f.write("\n".join(out) + "\n")
            return path
        except FileExistsError:
            path, n = d / f"{date}-{n}.md", n + 1


def parse_args():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=7)
    ap.add_argument(
        "--since",
        help="ISO timestamp; overrides --days (the SessionStart hook passes the last stamp)",
    )
    ap.add_argument("--model", default="sonnet")
    ap.add_argument(
        "--dry-run",
        action="store_true",
        help="print the prompt instead of calling the model",
    )
    ap.add_argument("--projects", type=Path, default=Path.home() / ".claude/projects")
    return ap.parse_args()


def main(a):
    root = Path(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()).resolve()
    if not (root / ".brain").is_dir():
        sys.exit(f"no .brain/ in {root}")
    since = datetime.fromisoformat(a.since) if a.since else datetime.now(timezone.utc) - timedelta(days=a.days)
    if since.tzinfo is None:  # a bare date typed by hand; transcripts are in UTC
        since = since.replace(tzinfo=timezone.utc)
    xs = list(exchanges(a.projects, root, since))
    # No new prompts still leaves the consistency check worth running.
    block, dropped = render_exchanges(xs) if xs else (f"(no new prompts since {since:%Y-%m-%d %H:%M})", 0)
    prompt = PROMPT.format(existing=existing(root / ".brain"), exchanges=block)
    note = f"{len(xs)} prompts" + (f", {dropped} oldest dropped for size" if dropped else "")
    if a.dry_run:
        print(prompt)
        return f"{note}, {len(prompt)} chars"

    r = subprocess.run(
        claude_cmd(a.model),
        input=prompt,
        # Silences the plugin's own hooks in the nested session, also when distill is run by hand.
        env={**os.environ, "BRAIN_DISTILL_CHILD": "1"},
        capture_output=True,
        text=True,
        encoding="utf-8",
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


def record(a, status, msg):
    """One status line the digest reads, so a failing background run doesn't go unnoticed.

    A dry run records nothing. A failed run puts the stamp back to its --since, so the next
    session start retries from there instead of skipping the failed week's prompts. A second
    failure in a row keeps the stamp's attempt time, so a failure that repeats waits a week
    instead of rerunning at every session start; either way the stamp's second line keeps
    --since, so the next run resumes there.
    """
    brain = Path(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()) / ".brain"
    if a.dry_run or not brain.is_dir():
        return
    failed_before = next(iter(lines(brain / ".distill-status")), "").startswith("error")
    line = " ".join(f"{status} {datetime.now():%Y-%m-%d %H:%M} {msg}".split())[:300]
    (brain / ".distill-status").write_text(line + "\n", encoding="utf-8")
    if status == "error" and a.since:
        stamp = brain / ".distill-stamp"
        retry = next(iter(lines(stamp)), a.since) if failed_before else a.since
        stamp.write_text(f"{retry}\n{a.since}\n")


if __name__ == "__main__":
    args = parse_args()
    try:
        msg = main(args)
    except SystemExit as e:
        if e.code not in (0, None):
            record(args, "error", str(e.code))
        raise
    except Exception as e:
        record(args, "error", f"{type(e).__name__}: {e}")
        raise
    print(msg)
    record(args, "ok", msg)
