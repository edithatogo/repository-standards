"""Advisory scope routing: no route grants acceptance."""

import unittest

from validation_scope import classify

OID = b"a" * 40


def row(path: bytes, status: bytes = b"M", old: bytes = b"100644", new: bytes = b"100644") -> bytes:
    return b":" + old + b" " + new + b" " + OID + b" " + OID + b" " + status + b"\0" + path + b"\0"


class ScopeTests(unittest.TestCase):
    def test_only_explicitly_reviewed_prose_gets_documentation_preview(self) -> None:
        self.assertEqual(classify(row(b"docs/guide.md"), ("docs/guide.md",), ()), "docs")
        self.assertEqual(classify(row(b"docs/other.md"), ("docs/guide.md",), ()), "full")

    def test_only_reviewed_python_modifications_get_shadow_selection(self) -> None:
        self.assertEqual(classify(row(b"tools/example.py"), (), ("tools/example.py",)), "shadow")
        self.assertEqual(classify(row(b"tools/other.py"), (), ("tools/example.py",)), "full")

    def test_mixed_or_empty_scope_defaults_to_full(self) -> None:
        self.assertEqual(classify(b"", ("docs/guide.md",), ()), "full")
        self.assertEqual(classify(row(b"docs/guide.md") + row(b"tools/example.py"), ("docs/guide.md",), ("tools/example.py",)), "full")

    def test_deletions_additions_renames_modes_and_duplicates_are_full(self) -> None:
        for diff in (row(b"docs/guide.md", b"D", new=b"000000"),
                     row(b"docs/guide.md", b"A", old=b"000000"),
                     row(b"docs/guide.md", b"R100") + b"docs/other.md\0",
                     row(b"docs/guide.md", new=b"120000"),
                     row(b"docs/guide.md", new=b"100755"),
                     row(b"docs/guide.md") * 2):
            with self.subTest(diff=diff):
                self.assertEqual(classify(diff, ("docs/guide.md",), ()), "full")

    def test_ambiguous_or_malformed_records_are_full(self) -> None:
        for path in (b"../docs/guide.md", b"docs//guide.md", b"docs/./guide.md", b"docs\\guide.md", b"docs/\xff.md", b"/docs/guide.md"):
            with self.subTest(path=path):
                self.assertEqual(classify(row(path), ("docs/guide.md",), ()), "full")
        self.assertEqual(classify(row(b"docs/guide.md")[:-1], ("docs/guide.md",), ()), "full")
        self.assertEqual(classify(b"garbage\0docs/guide.md\0", ("docs/guide.md",), ()), "full")

    def test_protected_or_wrong_file_types_cannot_be_allowlisted(self) -> None:
        for path in ("AGENTS.md", "conductor/plan.md", "docs/fixture.json", "docs/SKILL.md", "docs/README.md", "docs/security.md"):
            self.assertEqual(classify(row(path.encode()), (path,), ()), "full")
        for path in ("tests/conftest.py", "tools/__init__.py", "setup.py", "tools/resource.json"):
            self.assertEqual(classify(row(path.encode()), (), (path,)), "full")

    def test_actual_git_raw_format_and_resource_change(self) -> None:
        import subprocess
        from pathlib import Path
        from tempfile import TemporaryDirectory

        with TemporaryDirectory() as directory:
            root = Path(directory)
            def git(*args: str) -> bytes:
                return subprocess.check_output(("git", "-C", directory, *args))
            git("init", "-q")
            git("config", "user.name", "Synthetic")
            git("config", "user.email", "synthetic@example.invalid")
            (root / "docs").mkdir()
            (root / "docs/guide.md").write_text("old\n", encoding="utf-8")
            (root / "resource.json").write_text("{}\n", encoding="utf-8")
            git("add", ".")
            git("commit", "-qm", "baseline")
            (root / "docs/guide.md").write_text("new\n", encoding="utf-8")
            git("commit", "-qam", "prose")
            self.assertEqual(classify(git("diff", "--raw", "--no-abbrev", "--no-renames", "-z", "HEAD~1", "HEAD"), ("docs/guide.md",), ()), "docs")
            (root / "resource.json").write_text('{"changed": true}\n', encoding="utf-8")
            git("commit", "-qam", "resource")
            self.assertEqual(classify(git("diff", "--raw", "--no-abbrev", "--no-renames", "-z", "HEAD~2", "HEAD"), ("docs/guide.md",), ()), "full")
