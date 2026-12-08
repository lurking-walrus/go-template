#!/usr/bin/env python3
"""Checks the repository's Markdown and text files.

Run from the repository root. Reads every file git tracks and checks that:

1. No text file holds a merge-conflict marker.
2. Every relative link in a Markdown file points at a file or folder in the
   repository. Links to web pages, mail addresses and anchors on the same page
   are not followed. Files under docs/legal/templates/ are skipped: they are
   copied into other repositories, so their relative links (and their URL
   placeholders) only resolve once copied.

Prints each problem and exits non-zero when any check fails.
"""

from __future__ import annotations

import posixpath
import re
import subprocess
import sys
from pathlib import PurePosixPath

CONFLICT_MARKER = re.compile(rb"^(<<<<<<< |>>>>>>> |=======\r?$)", re.MULTILINE)
# [text](target) and [text](target "title"); images too.
INLINE_LINK = re.compile(r"\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)")
# [label]: target
REFERENCE_LINK = re.compile(r"^\s{0,3}\[[^\]]+\]:\s*<?(\S+?)>?(?:\s|$)", re.MULTILINE)
FENCE = re.compile(r"^(```|~~~).*?^\1", re.MULTILINE | re.DOTALL)
CODE_SPAN = re.compile(r"`[^`\n]*`")
EXTERNAL = re.compile(r"^([a-zA-Z][a-zA-Z0-9+.-]*:|//|#)")
SKIP_LINKS_UNDER = ("docs/legal/templates/",)


def tracked_files() -> list[str]:
    out = subprocess.run(
        ["git", "ls-files", "-z"], check=True, capture_output=True
    ).stdout
    return [path for path in out.decode("utf-8").split("\0") if path]


def main() -> int:
    files = tracked_files()
    problems: list[str] = []

    present: set[str] = set(files)
    for path in files:
        for parent in PurePosixPath(path).parents:
            if str(parent) != ".":
                present.add(str(parent))

    for path in files:
        with open(path, "rb") as handle:
            data = handle.read()
        if b"\0" in data[:8192]:
            continue
        if CONFLICT_MARKER.search(data):
            problems.append(f"{path}: merge-conflict marker")
        if not path.endswith(".md") or path.startswith(SKIP_LINKS_UNDER):
            continue
        text = CODE_SPAN.sub("", FENCE.sub("", data.decode("utf-8", errors="replace")))
        targets = INLINE_LINK.findall(text) + REFERENCE_LINK.findall(text)
        for target in targets:
            if EXTERNAL.match(target):
                continue
            target = target.split("#", 1)[0].split("?", 1)[0]
            if target.startswith("/"):
                resolved = posixpath.normpath(target.lstrip("/"))
            else:
                resolved = posixpath.normpath(
                    posixpath.join(posixpath.dirname(path), target)
                )
            if resolved.rstrip("/") not in present:
                problems.append(f"{path}: link to {target} does not resolve")

    for problem in problems:
        print(f"::error::{problem}")
    print(f"Checked {len(files)} files: {len(problems)} problem(s).")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
