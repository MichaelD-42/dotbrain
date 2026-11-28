#!/usr/bin/env python3
"""Project brain. `init` scaffolds .brain/; `context` prints the SessionStart digest (silent without .brain/)."""

import json
import os
import sys
from pathlib import Path

SEED = {
    "glossary.md": "# Glossary\n\n<!-- One `## Term` heading per entry, definition below it. Alphabetical. -->\n",
    "backlog.md": "# Backlog\n\n<!-- `- [ ] item` open, `- [x] item` done. Newest open items at the top. -->\n",
    "decisions.md": "# Decisions\n\n<!-- Append `## YYYY-MM-DD: choice`, then why and what lost. ADR-worthy ones go in adr/. -->\n",
}
DIRS = ("journal", "adr", "plans", "specs", "scripts", "rubrics", "evals")

GUIDE = """\
This repo keeps its project knowledge in `.brain/`: glossary.md, backlog.md, decisions.md, \
journal/YYYY-MM-DD.md, adr/, plans/, specs/, scripts/, rubrics/, evals/.
- Before calling work done, check it against any `.brain/rubrics/` file for that kind of artifact, \
and run any `.brain/evals/` suite that covers what you changed.
- Before asking about a term, a past choice or earlier work, search it: `rg --hidden <pattern> .brain` \
or Grep with path `.brain`. Plain `rg` skips hidden directories.
- Save superpowers plans to `.brain/plans/` and specs to `.brain/specs/`; this overrides the \
docs/superpowers default.
- Use the brain skill before writing to `.brain/`."""

# Caps keep the always-on context small; the rest is one grep away.
CAPS = {"backlog": 10, "journal_days": 2, "decisions": 5, "adr": 10, "glossary": 60}


def lines(path):
    return path.read_text().splitlines() if path.is_file() else []


def headings(path, level="## "):
    return [l[len(level) :].strip() for l in lines(path) if l.startswith(level)]


def capped(items, n):
    return items[:n] + ([f"... {len(items) - n} more"] if len(items) > n else [])


def init(root):
    b = root / ".brain"
    for d in DIRS:
        (b / d).mkdir(parents=True, exist_ok=True)
        (b / d / ".gitkeep").touch()
    for name, text in SEED.items():
        if not (b / name).exists():
            (b / name).write_text(text)
    marker = root / ".adr-dir"  # tells recording-decisions where ADRs live
    if not marker.exists():
        marker.write_text(".brain/adr\n")
    elif marker.read_text().strip() != ".brain/adr":
        print(
            f".adr-dir already points to {marker.read_text().strip()}; left unchanged"
        )
    print(f"brain ready at {b}")


def digest(b):
    sections = []
    backlog = [l[6:].strip() for l in lines(b / "backlog.md") if l.startswith("- [ ] ")]
    if backlog:
        sections.append(("Open backlog", capped(backlog, CAPS["backlog"])))
    for day in sorted((b / "journal").glob("*.md"))[-CAPS["journal_days"] :][::-1]:
        if h := headings(day):
            sections.append((f"Journal {day.stem}", h))
    if d := headings(b / "decisions.md"):
        sections.append(("Recent decisions", d[-CAPS["decisions"] :]))
    adrs = [
        f"{p.name[:4]} {next(iter(headings(p, '# ')), p.stem)}"
        for p in sorted((b / "adr").glob("[0-9][0-9][0-9][0-9]-*.md"))
    ]
    if adrs:
        sections.append(("ADRs", adrs[-CAPS["adr"] :]))
    # Listed in full: they only help if a session knows they exist.
    rubrics = [
        f"rubrics/{p.name}: {next(iter(headings(p, '# ')), p.stem)}"
        for p in sorted((b / "rubrics").glob("*.md"))
    ]
    evals = (
        [
            f"evals/{d.name}: {next(iter(headings(d / 'README.md', '# ')), 'no README.md')}"
            for d in sorted((b / "evals").iterdir())
            if d.is_dir()
        ]
        if (b / "evals").is_dir()
        else []
    )
    if rubrics or evals:
        sections.append(("Rubrics and evals", rubrics + evals))
    if terms := headings(b / "glossary.md"):
        sections.append(
            ("Glossary terms", [", ".join(capped(terms, CAPS["glossary"]))])
        )
    return "\n\n".join(
        f"{title}:\n" + "\n".join(f"- {i}" for i in items) for title, items in sections
    )


def context(root):
    b = root / ".brain"
    if not b.is_dir():
        return
    text = GUIDE + ("\n\n" + d if (d := digest(b)) else "")
    out = {
        "hookSpecificOutput": {
            "hookEventName": "SessionStart",
            "additionalContext": text,
        }
    }
    print(json.dumps(out))


def main(argv):
    cmds = {"init": init, "context": context}
    if len(argv) != 2 or argv[1] not in cmds:
        sys.exit(f"usage: brain.py {{{'|'.join(cmds)}}}")
    cmds[argv[1]](Path(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()))


if __name__ == "__main__":
    main(sys.argv)
