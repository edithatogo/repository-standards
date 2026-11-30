"""Conservative advisory routing for reviewed Git changes; never merge authority."""

from __future__ import annotations

import re

_RAW = re.compile(rb":100644 100644 [0-9a-f]{40} [0-9a-f]{40} M")
_PATH = re.compile(r"[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*")
_PROTECTED = frozenset({"agents.md", "skill.md", "readme.md", "security.md", "contributing.md", "constraints.md", "license.md", "code_of_conduct.md", "support.md"})


def classify(raw: bytes, docs: tuple[str, ...], python: tuple[str, ...]) -> str:
    """Classify a complete `git diff --raw --no-abbrev --no-renames -z` result.

    Allowlisted paths must have already had their consumers reviewed. Even a
    positive preview route still requires all normal acceptance checks.
    """
    if not raw or len(raw) > 65536 or not raw.endswith(b"\0"):
        return "full"
    fields = raw[:-1].split(b"\0")
    if len(fields) % 2 or len(fields) > 200:
        return "full"
    paths: set[str] = set()
    for index in range(0, len(fields), 2):
        if not _RAW.fullmatch(fields[index]):
            return "full"
        try:
            path = fields[index + 1].decode("ascii")
        except UnicodeDecodeError:
            return "full"
        if not _PATH.fullmatch(path) or any(part in {".", ".."} or part.startswith(".") for part in path.split("/")) or path in paths:
            return "full"
        paths.add(path)
    if all(
        path in docs and path.startswith(("docs/", "quality/"))
        and path.endswith(".md") and path.rsplit("/", 1)[-1].lower() not in _PROTECTED
        for path in paths
    ):
        return "docs"
    if all(
        path in python and path.startswith(("tools/", "scripts/", "tests/"))
        and path.endswith(".py") and not path.rsplit("/", 1)[-1].startswith("_")
        and path.rsplit("/", 1)[-1] != "conftest.py"
        for path in paths
    ):
        return "shadow"
    return "full"
