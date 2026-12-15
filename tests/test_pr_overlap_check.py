#!/usr/bin/env python3
"""Unit tests for scripts/pr_overlap_check.py."""

from __future__ import annotations

import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import patch
import urllib.error

import pr_overlap_check as poc


class _FakeResponse:
    def __init__(self, payload: object, *, status: int = 200, headers: dict[str, str] | None = None):
        self._raw = json.dumps(payload).encode("utf-8")
        self.status = status
        self.headers = headers or {}

    def read(self, limit: int = -1) -> bytes:
        return self._raw[:limit] if limit >= 0 else self._raw

    def __enter__(self) -> "_FakeResponse":
        return self

    def __exit__(self, exc_type, exc, tb) -> bool:
        return False


class _FakeOpener:
    def __init__(self, routes: dict[str, _FakeResponse | Exception]):
        self.routes = routes
        self.calls: list[tuple[str, float, dict[str, str]]] = []

    def open(self, request, timeout: float = 0):
        self.calls.append((request.full_url, timeout, dict(request.header_items())))
        item = self.routes.get(request.full_url)
        if item is None:
            raise urllib.error.HTTPError(request.full_url, 404, "Not Found", {}, None)
        if isinstance(item, Exception):
            raise item
        return item


class TestPrOverlapCheck(unittest.TestCase):
    def test_offline_json_overlaps_and_waves_path_graph(self) -> None:
        # P3 path graph: PR#10 -- PR#20 -- PR#30 (PR#10 and PR#30 do not overlap)
        snapshot = [
            {"number": 20, "title": "Center PR", "files": ["scripts/shared_a.py", "scripts/shared_b.py"]},
            {"number": 30, "title": "Right PR", "files": [{"filename": "scripts/shared_b.py"}, {"filename": "scripts/only_30.py"}]},
            {"number": 10, "title": "Left PR", "files": ["scripts/shared_a.py", "scripts/only_10.py"]},
        ]
        with tempfile.TemporaryDirectory() as tmp:
            snap_path = Path(tmp) / "prs.json"
            snap_path.write_text(json.dumps(snapshot), encoding="utf-8")

            out = io.StringIO()
            with redirect_stdout(out):
                rc = poc.main(["--prs-json", str(snap_path), "--fail-on-overlap", "--format", "json"])
            self.assertEqual(rc, 2)
            report = json.loads(out.getvalue())
            self.assertEqual(report["authority"], poc.AUTHORITY_READONLY)
            self.assertEqual(report["summary"]["open_pr_count"], 3)
            self.assertEqual(report["summary"]["overlap_pair_count"], 2)
            self.assertEqual(report["summary"]["wave_count"], 2)
            self.assertEqual(report["summary"]["max_parallel_wave_size"], 2)
            # Widest conflict-free wave scheduled first
            self.assertEqual(report["parallel_waves"][0]["members"], ["PR#10", "PR#30"])
            self.assertEqual(report["parallel_waves"][1]["members"], ["PR#20"])

            # Without --fail-on-overlap, exit code is 0
            out_ok = io.StringIO()
            with redirect_stdout(out_ok):
                rc_ok = poc.main(["--prs-json", str(snap_path), "--format", "markdown"])
            self.assertEqual(rc_ok, 0)
            self.assertIn("`PR#10`, `PR#30`", out_ok.getvalue())

    def test_wrapper_shapes_rename_tracking_and_determinism(self) -> None:
        prs_a = {
            "open_prs": [
                {
                    "number": 5,
                    "files": [
                        {"filename": "scripts/new_name.py", "previous_filename": "scripts/old_name.py"}
                    ],
                },
                {
                    "number": 2,
                    "files": ["scripts/old_name.py"],
                },
            ]
        }
        prs_b = {
            "pull_requests": list(reversed(prs_a["open_prs"]))
        }
        r1 = poc.analyze_overlaps(poc.parse_prs_payload(prs_a))
        r2 = poc.analyze_overlaps(poc.parse_prs_payload(prs_b))
        self.assertEqual(r1, r2)
        self.assertEqual(r1["summary"]["overlap_pair_count"], 1)
        self.assertEqual(r1["pairwise_overlaps"][0]["shared_paths"], ["scripts/old_name.py"])

    def test_graph_coloring_topologies(self) -> None:
        # 1. Disjoint -> single wave
        disjoint = [
            poc.PullRequestFiles(number=1, files=("a.py",)),
            poc.PullRequestFiles(number=2, files=("b.py",)),
            poc.PullRequestFiles(number=3, files=("c.py",)),
        ]
        rep_disjoint = poc.analyze_overlaps(disjoint)
        self.assertEqual(rep_disjoint["summary"]["wave_count"], 1)
        self.assertEqual(rep_disjoint["parallel_waves"][0]["members"], ["PR#1", "PR#2", "PR#3"])

        # 2. K3 clique -> 3 waves of 1
        clique = [
            poc.PullRequestFiles(number=1, files=("shared.py",)),
            poc.PullRequestFiles(number=2, files=("shared.py",)),
            poc.PullRequestFiles(number=3, files=("shared.py",)),
        ]
        rep_clique = poc.analyze_overlaps(clique)
        self.assertEqual(rep_clique["summary"]["wave_count"], 3)
        self.assertEqual([w["members"] for w in rep_clique["parallel_waves"]], [["PR#1"], ["PR#2"], ["PR#3"]])

        # 3. Star graph -> 4 leaves in Wave 1, hub in Wave 2
        star = [
            poc.PullRequestFiles(number=1, files=("f1.py", "f2.py", "f3.py", "f4.py")),
            poc.PullRequestFiles(number=2, files=("f1.py",)),
            poc.PullRequestFiles(number=3, files=("f2.py",)),
            poc.PullRequestFiles(number=4, files=("f3.py",)),
            poc.PullRequestFiles(number=5, files=("f4.py",)),
        ]
        rep_star = poc.analyze_overlaps(star)
        self.assertEqual(rep_star["summary"]["wave_count"], 2)
        self.assertEqual(rep_star["parallel_waves"][0]["members"], ["PR#2", "PR#3", "PR#4", "PR#5"])
        self.assertEqual(rep_star["parallel_waves"][1]["members"], ["PR#1"])

        # 4. P4 path -> 2 waves of 2
        p4 = [
            poc.PullRequestFiles(number=1, files=("e1.py",)),
            poc.PullRequestFiles(number=2, files=("e1.py", "e2.py")),
            poc.PullRequestFiles(number=3, files=("e2.py", "e3.py")),
            poc.PullRequestFiles(number=4, files=("e3.py",)),
        ]
        rep_p4 = poc.analyze_overlaps(p4)
        self.assertEqual(rep_p4["summary"]["wave_count"], 2)
        self.assertEqual(rep_p4["summary"]["max_parallel_wave_size"], 2)

    def test_directory_prefix_component_boundaries(self) -> None:
        prs = [
            poc.PullRequestFiles(number=1, files=("docs/",)),
            poc.PullRequestFiles(number=2, files=("docs/guide.md",)),
            poc.PullRequestFiles(number=3, files=("docs-other/guide.md",)),
        ]
        rep = poc.analyze_overlaps(prs)
        self.assertEqual(rep["summary"]["overlap_pair_count"], 1)
        self.assertEqual(rep["pairwise_overlaps"][0]["left"], "PR#1")
        self.assertEqual(rep["pairwise_overlaps"][0]["right"], "PR#2")
        self.assertEqual(rep["pairwise_overlaps"][0]["shared_paths"], ["docs/guide.md"])
        # PR#1 and PR#3 have no conflict
        self.assertEqual(rep["summary"]["wave_count"], 2)

    def test_candidate_only_and_exclude_pr(self) -> None:
        snapshot = [
            {"number": 1, "files": ["shared.py"]},
            {"number": 2, "files": ["shared.py"]},
            {"number": 3, "files": ["candidate_target.py"]},
        ]
        with tempfile.TemporaryDirectory() as tmp:
            snap_path = Path(tmp) / "prs.json"
            snap_path.write_text(json.dumps(snapshot), encoding="utf-8")

            # Candidate does NOT overlap any PR -> --candidate-only passes even though PR#1 & PR#2 overlap
            out1 = io.StringIO()
            with redirect_stdout(out1):
                rc1 = poc.main([
                    "--prs-json", str(snap_path),
                    "--candidate-files", "exclusive.py",
                    "--candidate-id", "wsC",
                    "--fail-on-overlap",
                    "--candidate-only",
                ])
            self.assertEqual(rc1, 0)
            rep1 = json.loads(out1.getvalue())
            self.assertTrue(rep1["summary"]["has_overlaps"])
            self.assertFalse(rep1["summary"]["has_candidate_overlaps"])

            # Candidate overlaps PR#3 -> --candidate-only exits 2
            out2 = io.StringIO()
            with redirect_stdout(out2):
                rc2 = poc.main([
                    "--prs-json", str(snap_path),
                    "--candidate-files", "candidate_target.py",
                    "--fail-on-overlap",
                    "--candidate-only",
                ])
            self.assertEqual(rc2, 2)

            # Excluding PR#3 removes the candidate conflict -> exits 0
            out3 = io.StringIO()
            with redirect_stdout(out3):
                rc3 = poc.main([
                    "--prs-json", str(snap_path),
                    "--exclude-pr", "3",
                    "--candidate-files", "candidate_target.py",
                    "--fail-on-overlap",
                    "--candidate-only",
                ])
            self.assertEqual(rc3, 0)

    def test_git_diff_base_uses_merge_base_handles_renames_and_untracked(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            repo.mkdir()

            def _git(*args: str) -> None:
                subprocess.run(
                    ["git", "-C", str(repo), *args],
                    check=True,
                    capture_output=True,
                    text=True,
                )

            _git("init", "-b", "main")
            _git("config", "user.name", "Fixture")
            _git("config", "user.email", "fixture@example.invalid")
            _git("config", "commit.gpgsign", "false")
            _git("config", "core.hooksPath", "/dev/null")

            (repo / "keep.py").write_text("v1\n", encoding="utf-8")
            (repo / "rename_me.py").write_text("original content for rename detection\n" * 5, encoding="utf-8")
            _git("add", ".")
            _git("commit", "-m", "base")

            # Create feature branch
            _git("checkout", "-b", "feature/test")
            _git("mv", "rename_me.py", "renamed.py")
            (repo / "branch_new.py").write_text("new\n", encoding="utf-8")
            _git("add", ".")
            _git("commit", "-m", "feature commit")

            # Advance main with unrelated file AFTER branching
            _git("checkout", "main")
            (repo / "main_only.py").write_text("main advance\n", encoding="utf-8")
            _git("add", "main_only.py")
            _git("commit", "-m", "advance main")

            # Return to feature branch; add unstaged tracked change and an untracked file
            _git("checkout", "feature/test")
            (repo / "keep.py").write_text("v2\n", encoding="utf-8")
            (repo / "untracked.py").write_text("scratch\n", encoding="utf-8")

            files_tracked = poc.collect_git_diff_files("main", repo_dir=repo, include_untracked=False)
            self.assertEqual(files_tracked, ["branch_new.py", "keep.py", "rename_me.py", "renamed.py"])
            self.assertNotIn("main_only.py", files_tracked)
            self.assertNotIn("untracked.py", files_tracked)

            files_with_untracked = poc.collect_git_diff_files("main", repo_dir=repo, include_untracked=True)
            self.assertIn("untracked.py", files_with_untracked)

    def test_github_api_pagination_timeout_and_fail_closed_truncation(self) -> None:
        base = "https://api.github.com/repos/example-org/sample-repo"
        routes = {
            f"{base}/pulls?state=open&per_page=100&page=1": _FakeResponse(
                [{"number": 11, "title": "First", "draft": False, "head": {"ref": "b1", "sha": "a" * 40}, "base": {"ref": "main"}}],
                headers={"Link": f'<{base}/pulls?state=open&per_page=100&page=2>; rel="next"'},
            ),
            f"{base}/pulls?state=open&per_page=100&page=2": _FakeResponse(
                [{"number": 12, "title": "Second", "draft": True, "head": {"ref": "b2", "sha": "b" * 40}, "base": {"ref": "main"}}],
            ),
            f"{base}/pulls/11/files?per_page=100&page=1": _FakeResponse(
                [{"filename": "scripts/a.py"}],
                headers={"Link": f'<{base}/pulls/11/files?per_page=100&page=2>; rel="next"'},
            ),
            f"{base}/pulls/11/files?per_page=100&page=2": _FakeResponse(
                [{"filename": "scripts/shared.py"}],
            ),
            f"{base}/pulls/12/files?per_page=100&page=1": _FakeResponse(
                [{"filename": "scripts/shared.py"}],
            ),
        }
        opener = _FakeOpener(routes)
        placeholder_token = "test-placeholder-auth-value"
        with patch.dict(os.environ, {"GITHUB_TOKEN": placeholder_token}, clear=False):
            prs = poc.fetch_open_prs_github(
                "example-org/sample-repo",
                timeout=30,
                opener=opener,
            )
        self.assertEqual([p.number for p in prs], [11, 12])
        self.assertEqual(prs[0].files, ("scripts/a.py", "scripts/shared.py"))
        self.assertEqual(prs[1].files, ("scripts/shared.py",))
        self.assertTrue(all(t == 30.0 for _, t, _ in opener.calls))
        # Verify bearer header sent
        self.assertTrue(
            all(hdrs.get("Authorization") == f"Bearer {placeholder_token}" for _, _, hdrs in opener.calls)
        )

        # Error message must NEVER leak token value
        err_opener = _FakeOpener({
            f"{base}/pulls?state=open&per_page=100&page=1": urllib.error.HTTPError(
                f"{base}/pulls?state=open&per_page=100&page=1", 403, "Forbidden", {}, None
            )
        })
        with self.assertRaises(poc.OverlapCheckError) as ctx:
            poc.fetch_open_prs_github("example-org/sample-repo", token=placeholder_token, opener=err_opener)
        self.assertNotIn(placeholder_token, str(ctx.exception))

        # Declared changed_files mismatch fails closed (prevents partial file view)
        trunc_opener = _FakeOpener({
            f"{base}/pulls?state=open&per_page=100&page=1": _FakeResponse(
                [{"number": 99, "title": "Huge", "draft": False, "changed_files": 5}]
            ),
            f"{base}/pulls/99/files?per_page=100&page=1": _FakeResponse(
                [{"filename": "a.py"}]
            ),
        })
        with self.assertRaises(poc.OverlapCheckError):
            poc.fetch_open_prs_github("example-org/sample-repo", opener=trunc_opener)

    def test_fail_closed_hardening_booleans_pr_numbers_and_traversal(self) -> None:
        # Reject booleans and malformed PR numbers
        for bad_num in (True, False, 0, -1, "42", 1.5, None, 2**63):
            with self.assertRaises(poc.OverlapCheckError):
                poc.validate_pr_number(bad_num)

        # Reject boolean and out-of-range timeouts
        for bad_timeout in (True, False, 0, -5, float("nan"), float("inf"), 121, "30"):
            with self.assertRaises(poc.OverlapCheckError):
                poc.validate_timeout(bad_timeout)

        # Reject path traversal and unsafe repository paths
        for bad_path in (
            "",
            "   ",
            "/etc/passwd",
            "../secret.py",
            "scripts/../secret.py",
            "scripts/./a.py",
            "scripts//a.py",
            "scripts\\a.py",
            ".git/config",
            "scripts/*.py",
            "C:foo.py",
            "scripts/a.py\x00",
            " scripts/a.py",
            "/",
        ):
            with self.assertRaises(poc.OverlapCheckError, msg=f"should reject {bad_path!r}"):
                poc.normalize_repo_path(bad_path)

        # Reject duplicate PR numbers, non-bool draft, bad git refs, bad repo slugs
        with self.assertRaises(poc.OverlapCheckError):
            poc.parse_prs_payload([
                {"number": 7, "files": ["a.py"]},
                {"number": 7, "files": ["b.py"]},
            ])
        with self.assertRaises(poc.OverlapCheckError):
            poc.parse_prs_payload([{"number": 7, "draft": 1, "files": ["a.py"]}])
        with self.assertRaises(poc.OverlapCheckError):
            poc.validate_git_ref("--exec=evil")
        with self.assertRaises(poc.OverlapCheckError):
            poc.validate_repo_slug("../evil")

        # Reject duplicate JSON keys and NaN
        with self.assertRaises(poc.OverlapCheckError):
            poc.load_strict_json_bytes(b'{"a":1,"a":2}', "dup")
        with self.assertRaises(poc.OverlapCheckError):
            poc.load_strict_json_bytes(b'{"a":NaN}', "nan")

        # Reject ambiguous wrapper object containing both pull_requests and open_prs
        with self.assertRaises(poc.OverlapCheckError):
            poc.parse_prs_payload({"pull_requests": [], "open_prs": []})

        # Reject symlink snapshot file
        with tempfile.TemporaryDirectory() as tmp:
            real_file = Path(tmp) / "real.json"
            real_file.write_text("[]", encoding="utf-8")
            link_file = Path(tmp) / "link.json"
            os.symlink(real_file, link_file)
            err = io.StringIO()
            with redirect_stderr(err):
                rc = poc.main(["--prs-json", str(link_file)])
            self.assertEqual(rc, 2)


    def test_file_versus_directory_conflicts_detected_and_separated_in_waves(self) -> None:
        # Exact Git tree D/F conflict: concrete file `config` vs `config/default.json`
        self.assertEqual(
            poc.compute_path_intersection(("config",), ("config/default.json",)),
            ("config", "config/default.json"),
        )
        # Symmetric check
        self.assertEqual(
            poc.compute_path_intersection(("config/default.json",), ("config",)),
            ("config", "config/default.json"),
        )
        # Deep nested D/F conflict
        self.assertEqual(
            poc.compute_path_intersection(("a/b",), ("a/b/c/d.json",)),
            ("a/b", "a/b/c/d.json"),
        )
        # Concrete file vs explicit directory prefix
        self.assertEqual(
            poc.compute_path_intersection(("config",), ("config/",)),
            ("config", "config/"),
        )
        self.assertEqual(
            poc.compute_path_intersection(("config/",), ("config",)),
            ("config", "config/"),
        )
        # Non-boundary sibling names and sibling files must NOT conflict
        self.assertEqual(
            poc.compute_path_intersection(
                ("config",),
                ("config_v2/default.json", "config.json"),
            ),
            (),
        )
        self.assertEqual(
            poc.compute_path_intersection(
                ("config/a.json",),
                ("config/b.json",),
            ),
            (),
        )

        # End-to-end CLI check: fails closed with exit 2 and separates into 2 waves
        with tempfile.TemporaryDirectory() as tmp:
            snap = Path(tmp) / "df_conflict.json"
            snap.write_text(
                json.dumps([
                    {"number": 10, "files": ["config"]},
                    {"number": 20, "files": ["config/default.json"]},
                    {"number": 30, "files": ["config_v2/default.json"]},
                ]),
                encoding="utf-8",
            )
            out = io.StringIO()
            with redirect_stdout(out):
                rc = poc.main(["--prs-json", str(snap), "--fail-on-overlap", "--format", "json"])
            self.assertEqual(rc, 2)
            report = json.loads(out.getvalue())
            self.assertTrue(report["summary"]["has_overlaps"])
            self.assertEqual(report["summary"]["overlap_pair_count"], 1)
            self.assertEqual(
                report["pairwise_overlaps"][0]["shared_paths"],
                ["config", "config/default.json"],
            )
            self.assertEqual(report["summary"]["wave_count"], 2)
            # PR#10 and PR#20 must never appear in the same wave
            for wave in report["parallel_waves"]:
                self.assertFalse({"PR#10", "PR#20"}.issubset(set(wave["members"])))

    def test_rejects_output_overwriting_input_snapshot_or_source_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo_dir = root / "repo"
            (repo_dir / "scripts").mkdir(parents=True)
            (repo_dir / ".git").mkdir(parents=True)
            tracked_file = repo_dir / "scripts" / "tool.py"
            tracked_file.write_text("print('source')\n", encoding="utf-8")

            snap = root / "prs.json"
            orig_snap = json.dumps([{"number": 1, "files": ["scripts/tool.py"]}])
            snap.write_text(orig_snap, encoding="utf-8")

            hardlink_snap = root / "prs_hardlink.json"
            os.link(snap, hardlink_snap)
            symlink_snap = root / "prs_symlink.json"
            os.symlink(snap, symlink_snap)

            forbidden_targets = [
                snap,
                hardlink_snap,
                symlink_snap,
                tracked_file,
                repo_dir / ".git" / "report.json",
            ]
            for target in forbidden_targets:
                err = io.StringIO()
                with redirect_stderr(err):
                    rc = poc.main([
                        "--prs-json", str(snap),
                        "--repo-dir", str(repo_dir),
                        "--output", str(target),
                    ])
                self.assertEqual(rc, 2, f"should reject --output {target}")
                self.assertIn("refusing", err.getvalue().lower())

            # Source and input snapshot remain byte-for-byte intact
            self.assertEqual(snap.read_text(encoding="utf-8"), orig_snap)
            self.assertEqual(tracked_file.read_text(encoding="utf-8"), "print('source')\n")

            # Safe report path succeeds
            safe_out = root / "overlap_report.json"
            rc_ok = poc.main([
                "--prs-json", str(snap),
                "--repo-dir", str(repo_dir),
                "--output", str(safe_out),
            ])
            self.assertEqual(rc_ok, 0)
            self.assertTrue(safe_out.exists())
            parsed = json.loads(safe_out.read_text(encoding="utf-8"))
            self.assertEqual(parsed["summary"]["open_pr_count"], 1)


if __name__ == "__main__":
    unittest.main()
