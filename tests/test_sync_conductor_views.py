#!/usr/bin/env python3
"""Unit tests for scripts/sync_conductor_views.py."""

from __future__ import annotations

import hashlib
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout

import sync_conductor_views as scv

REPO_ROOT = Path(__file__).resolve().parents[1]


def _write_track(
    conductor_dir: Path,
    track_id: str,
    metadata: dict | str | None,
    *,
    heading: str | None = None,
    plan_text: str | None = None,
    extra_files: dict[str, str] | None = None,
) -> Path:
    track_dir = conductor_dir / "tracks" / track_id
    track_dir.mkdir(parents=True, exist_ok=True)
    if heading is not None:
        (track_dir / "index.md").write_text(f"# {heading}\n\nSummary.\n", encoding="utf-8")
    if plan_text is not None:
        (track_dir / "plan.md").write_text(plan_text, encoding="utf-8")
    if extra_files:
        for rel, body in extra_files.items():
            target = track_dir / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(body, encoding="utf-8")
    if metadata is not None:
        if isinstance(metadata, str):
            (track_dir / "metadata.json").write_text(metadata, encoding="utf-8")
        else:
            (track_dir / "metadata.json").write_text(
                json.dumps(metadata, indent=2) + "\n", encoding="utf-8"
            )
    return track_dir


class TestSyncConductorViews(unittest.TestCase):
    def _build_clean_fixture(self, root: Path) -> Path:
        conductor = root / "conductor"
        (conductor / "tracks").mkdir(parents=True)
        (conductor / "merge-note.md").write_text("# Reconciliation\n", encoding="utf-8")

        _write_track(
            conductor,
            "frontier_01_alpha_20261113",
            {
                "track_id": "frontier_01_alpha_20261113",
                "type": "reconciliation",
                "priority": "P0",
                "status": "in_progress",
                "created_at": "2026-11-13",
                "updated_at": "2026-12-15",
                "dependencies": [],
                "implementation_complete": False,
                "hosted_canary_verified": False,
                "estate_rollout_verified": False,
                "frontier_certified": False,
                "reconciliation_record": "../../merge-note.md",
                "blockers": [{"id": "B1", "state": "open"}],
            },
            heading="Alpha inventory",
            plan_text="- [x] Step 1\n- [ ] Step 2\n",
        )
        _write_track(
            conductor,
            "frontier_05_release_20261113",
            {
                "track_id": "frontier_05_release_20261113",
                "type": "supply-chain",
                "priority": "P1",
                "status": "new",
                "created_at": "2026-11-13",
                "updated_at": "2026-12-15",
                "dependencies": ["frontier_01_alpha_20261113"],
                "implementation_complete": False,
                "hosted_canary_verified": False,
                "estate_rollout_verified": False,
                "frontier_certified": False,
                "open_external_gates": ["gate_a", "gate_b"],
            },
            heading="Release supply chain",
            plan_text="- [ ] Step 1\n",
        )
        _write_track(
            conductor,
            "active_policy_20261110",
            {
                "track_id": "active_policy_20261110",
                "type": "policy",
                "status": "completed",
                "created_at": "2026-11-10",
                "updated_at": "2026-12-01",
                "plan_tasks_completed": 2,
                "plan_tasks_total": 2,
            },
            heading="Completed policy track",
            plan_text="- [x] Done 1\n- [X] Done 2\n",
        )
        _write_track(
            conductor,
            "blocked_rollout_20261120",
            {
                "track_id": "blocked_rollout_20261120",
                "type": "security",
                "status": "blocked",
                "created_at": "2026-11-20",
                "updated_at": "2026-12-10",
            },
            heading="Blocked rollout",
        )

        # Mix single-line and multi-line checkbox bullets as in real conductor/tracks.md
        (conductor / "tracks.md").write_text(
            "# Tracks\n\n"
            "- [~] **P0 Alpha inventory** — [Track](tracks/frontier_01_alpha_20261113/index.md).\n"
            "- [ ] **P1 Release supply chain** — [Track](tracks/frontier_05_release_20261113/index.md).\n"
            "- [x] **Completed policy track**\n"
            "  [Track](tracks/active_policy_20261110/index.md)\n"
            "- [!] **Blocked rollout** — [Track](tracks/blocked_rollout_20261120/index.md).\n",
            encoding="utf-8",
        )
        return conductor

    def test_clean_check_and_json_report_determinism(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            conductor = self._build_clean_fixture(root)

            out1 = io.StringIO()
            with redirect_stdout(out1):
                rc1 = scv.main(["--conductor-dir", str(conductor), "--check", "--format", "json"])
            self.assertEqual(rc1, 0)
            payload1 = json.loads(out1.getvalue())
            self.assertTrue(payload1["ok"])
            self.assertTrue(payload1["metadata_ok"])
            self.assertEqual(payload1["authority"]["write_authorized"], False)
            self.assertEqual(payload1["authority"]["live_gate_evaluated"], False)
            self.assertEqual(payload1["summary"]["total_tracks"], 4)
            self.assertEqual(payload1["summary"]["frontier_tracks"], 2)
            self.assertEqual(payload1["summary"]["status_completed"], 1)
            self.assertEqual(payload1["summary"]["total_findings"], 0)

            # Frontier tracks sorted first by F-number
            ids = [t["track_id"] for t in payload1["tracks"]]
            self.assertEqual(ids[:2], ["frontier_01_alpha_20261113", "frontier_05_release_20261113"])
            self.assertEqual(payload1["tracks"][0]["frontier_code"], "F01")
            self.assertEqual(payload1["tracks"][0]["open_gates_count"], 1)
            self.assertEqual(payload1["tracks"][1]["frontier_code"], "F05")
            self.assertEqual(payload1["tracks"][1]["open_gates_count"], 2)
            self.assertIn("merge-note.md", payload1["tracks"][0]["linked_artifacts"])

            out2 = io.StringIO()
            with redirect_stdout(out2):
                rc2 = scv.main(["--conductor-dir", str(conductor), "--report", "--format", "json"])
            self.assertEqual(rc2, 0)
            self.assertEqual(out1.getvalue(), out2.getvalue())

            out_md = io.StringIO()
            with redirect_stdout(out_md):
                rc_md = scv.main(["--conductor-dir", str(conductor), "--report", "--format", "markdown"])
            self.assertEqual(rc_md, 0)
            self.assertIn("| F01 | `frontier_01_alpha_20261113` |", out_md.getvalue())
            self.assertIn("| F05 | `frontier_05_release_20261113` |", out_md.getvalue())

    def test_status_drift_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            conductor = self._build_clean_fixture(root)
            # Introduce real-world F05 drift: metadata says in_progress, tracks.md has [ ]
            f05_meta = conductor / "tracks" / "frontier_05_release_20261113" / "metadata.json"
            data = json.loads(f05_meta.read_text(encoding="utf-8"))
            data["status"] = "in_progress"
            f05_meta.write_text(json.dumps(data), encoding="utf-8")

            out = io.StringIO()
            with redirect_stdout(out):
                rc = scv.main(["--conductor-dir", str(conductor), "--check", "--format", "json"])
            self.assertEqual(rc, 2)
            report = json.loads(out.getvalue())
            self.assertFalse(report["ok"])
            self.assertTrue(report["metadata_ok"])
            codes = [(f["code"], f["track_id"]) for f in report["findings"]]
            self.assertIn(("status_drift", "frontier_05_release_20261113"), codes)

    def test_missing_and_unparseable_metadata_fail_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            conductor = self._build_clean_fixture(root)
            _write_track(conductor, "missing_meta_20261201", None, heading="Missing meta")
            _write_track(conductor, "bad_json_20261201", "{not valid json", heading="Bad JSON")
            _write_track(
                conductor,
                "dup_key_20261201",
                '{"track_id":"dup_key_20261201","status":"new","status":"in_progress"}',
            )
            _write_track(
                conductor,
                "nan_json_20261201",
                '{"track_id":"nan_json_20261201","status":"new","score":NaN}',
            )

            out = io.StringIO()
            with redirect_stdout(out):
                rc_check = scv.main(["--conductor-dir", str(conductor), "--check", "--format", "json"])
            self.assertEqual(rc_check, 2)
            report = json.loads(out.getvalue())
            self.assertFalse(report["metadata_ok"])
            found = {(f["code"], f["track_id"]) for f in report["findings"]}
            self.assertIn(("missing_metadata", "missing_meta_20261201"), found)
            self.assertIn(("malformed_metadata", "bad_json_20261201"), found)
            self.assertIn(("malformed_metadata", "dup_key_20261201"), found)
            self.assertIn(("malformed_metadata", "nan_json_20261201"), found)

            # --report also exits 2 when metadata is missing/malformed
            out_rep = io.StringIO()
            with redirect_stdout(out_rep):
                rc_rep = scv.main(["--conductor-dir", str(conductor), "--report", "--format", "json"])
            self.assertEqual(rc_rep, 2)

            # --render refuses to render or write when metadata is missing/malformed
            tracks_before = (conductor / "tracks.md").read_bytes()
            err = io.StringIO()
            with redirect_stderr(err):
                rc_ren = scv.main(["--conductor-dir", str(conductor), "--render", "--write"])
            self.assertEqual(rc_ren, 2)
            self.assertEqual((conductor / "tracks.md").read_bytes(), tracks_before)

    def test_rejects_booleans_for_ints_and_ints_for_bools(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            conductor = root / "conductor"
            (conductor / "tracks").mkdir(parents=True)
            _write_track(
                conductor,
                "bool_as_int_20261201",
                {
                    "track_id": "bool_as_int_20261201",
                    "status": "in_progress",
                    "created_at": "2026-12-01",
                    "updated_at": "2026-12-02",
                    "plan_tasks_completed": True,
                    "plan_tasks_total": False,
                    "related_issues": [True],
                    "implementation_complete": 1,
                    "source_candidate_receipt": {"pull_request": True},
                },
            )
            result = scv.audit_conductor(conductor, use_tracks_md=False)
            self.assertFalse(result.ok)
            self.assertFalse(result.metadata_ok)
            messages = [f.message for f in result.findings if f.code == "malformed_metadata"]
            joined = "\n".join(messages)
            self.assertIn("plan_tasks_completed", joined)
            self.assertIn("plan_tasks_total", joined)
            self.assertIn("related_issues", joined)
            self.assertIn("implementation_complete", joined)
            self.assertIn("pull_request", joined)

    def test_rejects_bad_timestamps_task_counts_and_completed_open_tasks(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            conductor = root / "conductor"
            (conductor / "tracks").mkdir(parents=True)
            _write_track(
                conductor,
                "bad_dates_20261201",
                {
                    "track_id": "wrong_id_name",
                    "status": "unknown_state",
                    "created_at": "2026-12-10",
                    "updated_at": "2026-12-01",
                    "plan_tasks_completed": 5,
                    "plan_tasks_total": 3,
                    "dependencies": ["bad_dates_20261201", "nonexistent_track"],
                },
            )
            _write_track(
                conductor,
                "premature_done_20261201",
                {
                    "track_id": "premature_done_20261201",
                    "status": "completed",
                    "created_at": "2026-12-01",
                    "updated_at": "2026-12-02",
                },
                plan_text="- [x] Done\n- [ ] Still open\n",
            )
            result = scv.audit_conductor(conductor, use_tracks_md=False)
            self.assertFalse(result.ok)
            codes = {(f.code, f.track_id) for f in result.findings}
            self.assertIn(("malformed_metadata", "bad_dates_20261201"), codes)
            self.assertIn(("dangling_dependency", "bad_dates_20261201"), codes)
            self.assertIn(("completed_with_open_plan_tasks", "premature_done_20261201"), codes)

    def test_rejects_path_traversal_and_symlinks(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            outside = root / "outside.txt"
            outside.write_text("secret", encoding="utf-8")
            conductor = root / "conductor"
            (conductor / "tracks").mkdir(parents=True)

            # Traversal in *_record and in source_candidate_receipt.artifacts
            _write_track(
                conductor,
                "escape_track_20261201",
                {
                    "track_id": "escape_track_20261201",
                    "status": "in_progress",
                    "created_at": "2026-12-01",
                    "acceptance_record": "../../../outside.txt",
                    "source_candidate_receipt": {
                        "artifacts": ["../outside.txt"],
                    },
                },
            )
            # Symlink track directory
            sym_dir = conductor / "tracks" / "symlink_track_20261201"
            os.symlink(outside.parent, sym_dir)

            # Unsafe link inside tracks.md
            (conductor / "tracks.md").write_text(
                "# Tracks\n\n"
                "- [~] **Escape** — [Track](tracks/escape_track_20261201/../../outside.txt).\n"
                "- [~] **Orphan** — [Track](tracks/ghost_track_20261201/index.md).\n",
                encoding="utf-8",
            )
            result = scv.audit_conductor(conductor, repo_root=root)
            self.assertFalse(result.ok)
            codes = {f.code for f in result.findings}
            self.assertIn("unsafe_path", codes)
            self.assertIn("orphan_tracks_md_entry", codes)

    def test_render_does_not_overwrite_without_write_and_round_trips_cleanly(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            conductor = self._build_clean_fixture(root)
            tracks_md = conductor / "tracks.md"
            # Introduce drift in tracks.md
            tracks_md.write_text("# Stale tracks\n\n- [ ] **Old** — [Track](tracks/frontier_01_alpha_20261113/index.md).\n", encoding="utf-8")
            stale_bytes = tracks_md.read_bytes()

            # --render without --write MUST NOT overwrite tracks.md
            out = io.StringIO()
            with redirect_stdout(out):
                rc = scv.main(["--conductor-dir", str(conductor), "--render"])
            self.assertEqual(rc, 0)
            self.assertEqual(tracks_md.read_bytes(), stale_bytes)
            self.assertIn("tracks/frontier_01_alpha_20261113/index.md", out.getvalue())

            # --write without --render is rejected
            err = io.StringIO()
            with redirect_stderr(err):
                rc_bad = scv.main(["--conductor-dir", str(conductor), "--check", "--write"])
            self.assertEqual(rc_bad, 2)
            self.assertEqual(tracks_md.read_bytes(), stale_bytes)

            # --render --output without --write is rejected
            err2 = io.StringIO()
            with redirect_stderr(err2):
                rc_bad2 = scv.main([
                    "--conductor-dir", str(conductor), "--render", "--output", str(root / "out.md")
                ])
            self.assertEqual(rc_bad2, 2)
            self.assertFalse((root / "out.md").exists())

            # --render --write updates tracks.md deterministically and passes --check
            out_w1 = io.StringIO()
            with redirect_stdout(out_w1):
                rc_w1 = scv.main(["--conductor-dir", str(conductor), "--render", "--write"])
            self.assertEqual(rc_w1, 0)
            written1 = tracks_md.read_bytes()
            self.assertNotEqual(written1, stale_bytes)

            # Round-trip --check passes cleanly with 0 findings
            out_chk = io.StringIO()
            with redirect_stdout(out_chk):
                rc_chk = scv.main(["--conductor-dir", str(conductor), "--check", "--format", "json"])
            self.assertEqual(rc_chk, 0)
            self.assertTrue(json.loads(out_chk.getvalue())["ok"])

            # Idempotent second render produces identical bytes
            out_w2 = io.StringIO()
            with redirect_stdout(out_w2):
                rc_w2 = scv.main(["--conductor-dir", str(conductor), "--render", "--write"])
            self.assertEqual(rc_w2, 0)
            self.assertEqual(tracks_md.read_bytes(), written1)

    def test_optional_tracks_md_modes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            conductor = self._build_clean_fixture(root)
            (conductor / "tracks.md").unlink()

            # Absent default tracks.md works cleanly when auditing metadata.json
            out = io.StringIO()
            with redirect_stdout(out):
                rc = scv.main(["--conductor-dir", str(conductor), "--check", "--format", "json"])
            self.assertEqual(rc, 0)
            payload = json.loads(out.getvalue())
            self.assertFalse(payload["tracks_md_present"])
            self.assertTrue(payload["ok"])

            # Explicit --tracks-md pointing to missing file fails closed
            err = io.StringIO()
            with redirect_stderr(err):
                rc_miss = scv.main([
                    "--conductor-dir", str(conductor),
                    "--tracks-md", str(conductor / "missing.md"),
                    "--check",
                ])
            self.assertEqual(rc_miss, 2)

    def test_live_repository_conductor_readonly_inspection(self) -> None:
        conductor_dir = REPO_ROOT / "conductor"
        tracks_md = conductor_dir / "tracks.md"
        before_sha = hashlib.sha256(tracks_md.read_bytes()).hexdigest()

        result = scv.audit_conductor(conductor_dir, repo_root=REPO_ROOT)
        frontier_codes = {t.frontier_code for t in result.tracks if t.frontier_code is not None}
        self.assertEqual(frontier_codes, {"F01", "F02", "F03", "F04", "F05", "F06", "F07"})

        # All present metadata.json files on main must parse without schema false positives
        malformed = [f for f in result.findings if f.code == "malformed_metadata"]
        self.assertEqual(malformed, [], f"unexpected malformed metadata on main: {malformed}")

        # Live repository Conductor state must be drift-free (zero findings)
        self.assertEqual(result.findings, [], f"unexpected live Conductor drift: {result.findings}")
        self.assertTrue(result.ok)

        # CLI --check must exit 0 and never mutate tracks.md
        out = io.StringIO()
        with redirect_stdout(out):
            rc = scv.main(["--root", str(REPO_ROOT), "--check", "--format", "json"])
        self.assertEqual(rc, 0)
        payload = json.loads(out.getvalue())
        self.assertEqual(payload["authority"], scv.AUTHORITY_READONLY)
        self.assertEqual(payload["summary"]["frontier_tracks"], 7)
        self.assertEqual(payload["summary"]["total_tracks"], len(payload["tracks"]))
        self.assertEqual(payload["summary"]["status_unknown"], 0)
        for status in scv.VALID_STATUSES:
            self.assertEqual(
                payload["summary"][f"status_{status}"],
                sum(track["status"] == status for track in payload["tracks"]),
            )
        for track in payload["tracks"]:
            self.assertIn(track["status"], scv.VALID_STATUSES)
            metadata_path = conductor_dir / track["directory"] / "metadata.json"
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
            self.assertEqual(track["track_id"], metadata["track_id"])
            self.assertEqual(track["status"], metadata["status"])
            if track["status"] == "completed":
                self.assertEqual(track["open_gates_count"], 0, track["track_id"])
                self.assertIn(track["plan_tasks_open"], (0, None), track["track_id"])

        after_sha = hashlib.sha256(tracks_md.read_bytes()).hexdigest()
        self.assertEqual(before_sha, after_sha)


    def test_rejects_output_overwriting_conductor_source_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            conductor = root / "conductor"
            _write_track(
                conductor,
                "frontier_01_alpha_20261113",
                {
                    "track_id": "frontier_01_alpha_20261113",
                    "type": "frontier",
                    "status": "in_progress",
                    "created_at": "2026-11-13T00:00:00Z",
                    "updated_at": "2026-12-01T00:00:00Z",
                    "description": "Frontier 01: Alpha",
                },
                plan_text="# Plan\n- [ ] open task\n",
            )
            (conductor / "index.md").write_text("# Conductor Index\n", encoding="utf-8")
            tracks_md = conductor / "tracks.md"
            tracks_md.write_text(
                "- [~] **F01 Alpha** — [Track](tracks/frontier_01_alpha_20261113/index.md)\n",
                encoding="utf-8",
            )
            meta_file = conductor / "tracks" / "frontier_01_alpha_20261113" / "metadata.json"
            plan_file = conductor / "tracks" / "frontier_01_alpha_20261113" / "plan.md"
            index_file = conductor / "index.md"

            orig_meta = meta_file.read_text(encoding="utf-8")
            orig_plan = plan_file.read_text(encoding="utf-8")
            orig_index = index_file.read_text(encoding="utf-8")
            orig_tracks = tracks_md.read_text(encoding="utf-8")

            # Hardlink and symlink aliases pointing to metadata.json outside conductor/
            hardlink_alias = root / "meta_hardlink.json"
            os.link(meta_file, hardlink_alias)
            symlink_alias = root / "meta_symlink.json"
            os.symlink(meta_file, symlink_alias)

            # --report and --check must reject writing to any Conductor source file or alias
            forbidden_report_targets = [
                meta_file,
                plan_file,
                index_file,
                tracks_md,
                conductor / "new_report.json",
                hardlink_alias,
                symlink_alias,
            ]
            for mode_flag in ("--report", "--check"):
                for target in forbidden_report_targets:
                    err = io.StringIO()
                    with redirect_stderr(err):
                        rc = scv.main([
                            "--conductor-dir", str(conductor),
                            mode_flag, "--format", "json",
                            "--output", str(target),
                        ])
                    self.assertEqual(rc, 2, f"{mode_flag} should reject --output {target}")
                    self.assertIn("refusing", err.getvalue().lower())

            # --render --write must reject overwriting metadata, plans, index.md, or anything inside tracks/
            forbidden_render_calls = [
                ["--conductor-dir", str(conductor), "--render", "--write", "--output", str(meta_file)],
                ["--conductor-dir", str(conductor), "--render", "--write", "--output", str(plan_file)],
                ["--conductor-dir", str(conductor), "--render", "--write", "--output", str(index_file)],
                ["--conductor-dir", str(conductor), "--render", "--write", "--tracks-md", str(meta_file)],
                ["--conductor-dir", str(conductor), "--render", "--write", "--output", str(hardlink_alias)],
            ]
            for argv in forbidden_render_calls:
                err = io.StringIO()
                with redirect_stderr(err):
                    rc = scv.main(argv)
                self.assertEqual(rc, 2, f"expected failure for {argv}")

            # Verify every Conductor source file remained byte-for-byte untouched
            self.assertEqual(meta_file.read_text(encoding="utf-8"), orig_meta)
            self.assertEqual(plan_file.read_text(encoding="utf-8"), orig_plan)
            self.assertEqual(index_file.read_text(encoding="utf-8"), orig_index)
            self.assertEqual(tracks_md.read_text(encoding="utf-8"), orig_tracks)

            # Legitimate external report path and canonical tracks.md render must still succeed
            safe_report = root / "readiness_report.json"
            rc_report = scv.main([
                "--conductor-dir", str(conductor),
                "--report", "--format", "json",
                "--output", str(safe_report),
            ])
            self.assertEqual(rc_report, 0)
            self.assertTrue(safe_report.exists())
            parsed_report = json.loads(safe_report.read_text(encoding="utf-8"))
            self.assertEqual(parsed_report["summary"]["total_tracks"], 1)

            out_render = io.StringIO()
            with redirect_stdout(out_render):
                rc_render = scv.main(["--conductor-dir", str(conductor), "--render", "--write"])
            self.assertEqual(rc_render, 0)
            self.assertEqual(meta_file.read_text(encoding="utf-8"), orig_meta)

    def test_conductor_workflow_enforces_view_sync_check(self) -> None:
        workflow_path = REPO_ROOT / ".github" / "workflows" / "conductor.yml"
        text = workflow_path.read_text(encoding="utf-8")
        # Match executable lines, including the run block. A comment,
        # a different interpreter or a missing selector must fail here.
        step = (
            "      - name: Verify Conductor views and metadata coherence\n"
            "        run: |\n"
            "          python scripts/sync_conductor_views.py --root . --check --format json\n"
            "          PYTHONPATH=scripts python -m unittest discover -s tests "
            "-p test_sync_conductor_views.py -v\n"
        )
        self.assertEqual(text.count(step), 1)
        self.assertEqual(text.count("scripts/sync_conductor_views.py"), 1)
        self.assertIn("concurrency:", text)
        self.assertIn("timeout-minutes:", text)
        self.assertIn("persist-credentials: false", text)
        self.assertIn("contents: read", text)

    @staticmethod
    def _valid_publication_receipt() -> dict:
        return {
            "schema_version": 1,
            "receipt_id": "pub-canary-01",
            "state": "validated",
            "validation_checks": {
                "citations": "pass",
                "numeric_parity": "pass",
                "figure_provenance": "pass",
                "layout": "pass",
                "accessibility": "pass",
                "audience_rights": "pass",
            },
            "editorial_shadow": {"approval_granted": False},
            "release_authorized": False,
            "scientific_acceptance_inferred": False,
        }

    def test_optional_publication_profile_receipt_v1_audit_and_views(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            conductor = root / "conductor"
            (conductor / "tracks").mkdir(parents=True)
            valid_receipt = self._valid_publication_receipt()
            _write_track(
                conductor,
                "with_pub_20261226",
                {
                    "track_id": "with_pub_20261226",
                    "status": "in_progress",
                    "created_at": "2026-12-26",
                    "updated_at": "2026-12-26",
                    "publication_profile": {
                        "profile": "continuous-publication-v1",
                        "enabled": True,
                        "receipt_path": "conductor/tracks/with_pub_20261226/receipt.json",
                    },
                },
                heading="With publication profile",
                plan_text="- [ ] Step 1\n",
                extra_files={"receipt.json": json.dumps(valid_receipt) + "\n"},
            )
            _write_track(
                conductor,
                "without_pub_20261226",
                {
                    "track_id": "without_pub_20261226",
                    "status": "new",
                    "created_at": "2026-12-26",
                    "updated_at": "2026-12-26",
                },
                heading="Without publication profile",
                plan_text="- [ ] Step 1\n",
            )
            result = scv.audit_conductor(conductor, use_tracks_md=False, repo_root=root)
            self.assertTrue(result.ok, result.findings)
            payload = result.to_dict()
            self.assertEqual(payload["authority"], scv.AUTHORITY_READONLY)
            by_id = {t["track_id"]: t for t in payload["tracks"]}
            self.assertEqual(
                by_id["with_pub_20261226"]["publication_profile"],
                {
                    "profile": "continuous-publication-v1",
                    "enabled": True,
                    "receipt_path": "conductor/tracks/with_pub_20261226/receipt.json",
                    "receipt_state": "validated",
                    "release_authorized": False,
                },
            )
            self.assertNotIn("publication_profile", by_id["without_pub_20261226"])

            # Invalid configs and receipt invariants fail closed.
            _write_track(
                conductor,
                "bad_extra_20261226",
                {
                    "track_id": "bad_extra_20261226",
                    "status": "in_progress",
                    "created_at": "2026-12-26",
                    "updated_at": "2026-12-26",
                    "publication_profile": {
                        "profile": "continuous-publication-v1",
                        "enabled": 1,
                        "extra": True,
                    },
                },
                heading="Bad extra and bool",
                plan_text="- [ ] Step 1\n",
            )
            _write_track(
                conductor,
                "bad_prof_20261226",
                {
                    "track_id": "bad_prof_20261226",
                    "status": "in_progress",
                    "created_at": "2026-12-26",
                    "updated_at": "2026-12-26",
                    "publication_profile": {
                        "profile": "..",
                        "enabled": True,
                        "receipt_path": "a\nb.json",
                    },
                },
                heading="Bad profile and control char",
                plan_text="- [ ] Step 1\n",
            )
            bad_rel = self._valid_publication_receipt()
            bad_rel["release_authorized"] = True
            _write_track(
                conductor,
                "bad_rel_20261226",
                {
                    "track_id": "bad_rel_20261226",
                    "status": "in_progress",
                    "created_at": "2026-12-26",
                    "updated_at": "2026-12-26",
                    "publication_profile": {
                        "profile": "continuous-publication-v1",
                        "enabled": True,
                        "receipt_path": "conductor/tracks/bad_rel_20261226/receipt.json",
                    },
                },
                heading="Bad release flag",
                plan_text="- [ ] Step 1\n",
                extra_files={"receipt.json": json.dumps(bad_rel) + "\n"},
            )
            bad_shadow = self._valid_publication_receipt()
            bad_shadow["editorial_shadow"] = {"approval_granted": True}
            _write_track(
                conductor,
                "bad_shadow_20261226",
                {
                    "track_id": "bad_shadow_20261226",
                    "status": "in_progress",
                    "created_at": "2026-12-26",
                    "updated_at": "2026-12-26",
                    "publication_profile": {
                        "profile": "continuous-publication-v1",
                        "enabled": True,
                        "receipt_path": "conductor/tracks/bad_shadow_20261226/receipt.json",
                    },
                },
                heading="Bad shadow",
                plan_text="- [ ] Step 1\n",
                extra_files={"receipt.json": json.dumps(bad_shadow) + "\n"},
            )
            bad_gate = self._valid_publication_receipt()
            bad_gate["validation_checks"]["layout"] = "fail"
            bad_gate["schema_version"] = True
            bad_gate["scientific_acceptance_inferred"] = True
            _write_track(
                conductor,
                "bad_gate_20261226",
                {
                    "track_id": "bad_gate_20261226",
                    "status": "in_progress",
                    "created_at": "2026-12-26",
                    "updated_at": "2026-12-26",
                    "publication_profile": {
                        "profile": "continuous-publication-v1",
                        "enabled": True,
                        "receipt_path": "conductor/tracks/bad_gate_20261226/receipt.json",
                    },
                },
                heading="Bad gate",
                plan_text="- [ ] Step 1\n",
                extra_files={"receipt.json": json.dumps(bad_gate) + "\n"},
            )
            with tempfile.TemporaryDirectory() as outside:
                ext = Path(outside)
                (ext / "receipt.json").write_text(json.dumps(valid_receipt) + "\n", encoding="utf-8")
                (root / "symdir").symlink_to(ext, target_is_directory=True)
                _write_track(
                    conductor,
                    "bad_sym_20261226",
                    {
                        "track_id": "bad_sym_20261226",
                        "status": "in_progress",
                        "created_at": "2026-12-26",
                        "updated_at": "2026-12-26",
                        "publication_profile": {
                            "profile": "continuous-publication-v1",
                            "enabled": True,
                            "receipt_path": "symdir/receipt.json",
                        },
                    },
                    heading="Bad symlink",
                    plan_text="- [ ] Step 1\n",
                )
                bad_res = scv.audit_conductor(conductor, use_tracks_md=False, repo_root=root)
                self.assertFalse(bad_res.ok)
                self.assertTrue(any(f.track_id == "bad_sym_20261226" and f.code == "unsafe_path" for f in bad_res.findings))
                self.assertTrue(any(f.track_id == "bad_prof_20261226" and f.code == "unsafe_path" for f in bad_res.findings))
                self.assertTrue(any(f.track_id == "bad_prof_20261226" and f.code == "malformed_metadata" for f in bad_res.findings))
                for tid in ("bad_extra_20261226", "bad_rel_20261226", "bad_shadow_20261226", "bad_gate_20261226"):
                    self.assertTrue(
                        any(f.track_id == tid and f.code == "malformed_metadata" for f in bad_res.findings),
                        f"expected malformed_metadata for {tid}",
                    )

            # Edge cases: unhashable JSON, unsafe path with "does not exist", missing receipt, hardlink, released/failed.
            unhashable = self._valid_publication_receipt()
            unhashable["state"] = []
            unhashable["validation_checks"]["layout"] = {}
            _write_track(
                conductor,
                "bad_unhash_20261226",
                {
                    "track_id": "bad_unhash_20261226",
                    "status": "in_progress",
                    "created_at": "2026-12-26",
                    "updated_at": "2026-12-26",
                    "publication_profile": {
                        "profile": "continuous-publication-v1",
                        "enabled": True,
                        "receipt_path": "conductor/tracks/bad_unhash_20261226/receipt.json",
                    },
                },
                heading="Unhashable JSON",
                plan_text="- [ ] Step 1\n",
                extra_files={"receipt.json": json.dumps(unhashable) + "\n"},
            )
            _write_track(
                conductor,
                "bad_spoof_missing_20261226",
                {
                    "track_id": "bad_spoof_missing_20261226",
                    "status": "in_progress",
                    "created_at": "2026-12-26",
                    "updated_at": "2026-12-26",
                    "publication_profile": {
                        "profile": "continuous-publication-v1",
                        "enabled": True,
                        "receipt_path": "../does not exist.json",
                    },
                },
                heading="Unsafe path spoofing missing",
                plan_text="- [ ] Step 1\n",
            )
            _write_track(
                conductor,
                "missing_rec_20261226",
                {
                    "track_id": "missing_rec_20261226",
                    "status": "in_progress",
                    "created_at": "2026-12-26",
                    "updated_at": "2026-12-26",
                    "publication_profile": {
                        "profile": "continuous-publication-v1",
                        "enabled": True,
                        "receipt_path": "conductor/tracks/missing_rec_20261226/absent.json",
                    },
                },
                heading="Missing receipt",
                plan_text="- [ ] Step 1\n",
            )
            _write_track(
                conductor,
                "bad_dup_20261226",
                {
                    "track_id": "bad_dup_20261226",
                    "status": "in_progress",
                    "created_at": "2026-12-26",
                    "updated_at": "2026-12-26",
                    "publication_profile": {
                        "profile": "continuous-publication-v1",
                        "enabled": True,
                        "receipt_path": "conductor/tracks/bad_dup_20261226/receipt.json",
                    },
                },
                heading="Duplicate key",
                plan_text="- [ ] Step 1\n",
                extra_files={"receipt.json": '{"schema_version":1,"schema_version":1}\n'},
            )
            import os as _os
            hl_src = conductor / "tracks" / "with_pub_20261226" / "receipt.json"
            _write_track(
                conductor,
                "bad_hl_20261226",
                {
                    "track_id": "bad_hl_20261226",
                    "status": "in_progress",
                    "created_at": "2026-12-26",
                    "updated_at": "2026-12-26",
                    "publication_profile": {
                        "profile": "continuous-publication-v1",
                        "enabled": True,
                        "receipt_path": "conductor/tracks/bad_hl_20261226/receipt.json",
                    },
                },
                heading="Hardlink receipt",
                plan_text="- [ ] Step 1\n",
            )
            _os.link(hl_src, conductor / "tracks" / "bad_hl_20261226" / "receipt.json")

            edge_res = scv.audit_conductor(conductor, use_tracks_md=False, repo_root=root)
            self.assertTrue(any(f.track_id == "bad_unhash_20261226" and f.code == "malformed_metadata" for f in edge_res.findings))
            self.assertTrue(any(f.track_id == "bad_spoof_missing_20261226" and f.code == "unsafe_path" for f in edge_res.findings))
            self.assertTrue(any(f.track_id == "missing_rec_20261226" and f.code == "missing_linked_artifact" for f in edge_res.findings))
            self.assertTrue(any(f.track_id == "bad_dup_20261226" and f.code == "malformed_metadata" for f in edge_res.findings))
            self.assertTrue(any(f.track_id == "bad_hl_20261226" and f.code == "malformed_metadata" for f in edge_res.findings))
            (conductor / "tracks" / "bad_hl_20261226" / "receipt.json").unlink()

            # Valid released and failed states accepted cleanly.
            with tempfile.TemporaryDirectory() as tmp2:
                root2 = Path(tmp2)
                c2 = root2 / "conductor"
                (c2 / "tracks").mkdir(parents=True)
                released = self._valid_publication_receipt()
                released["state"] = "released"
                released["release_authorized"] = True
                failed = self._valid_publication_receipt()
                failed["state"] = "failed"
                failed["validation_checks"]["citations"] = "fail"
                _write_track(
                    c2, "rel_ok_20261226",
                    {
                        "track_id": "rel_ok_20261226", "status": "in_progress",
                        "created_at": "2026-12-26", "updated_at": "2026-12-26",
                        "publication_profile": {
                            "profile": "continuous-publication-v1", "enabled": True,
                            "receipt_path": "conductor/tracks/rel_ok_20261226/receipt.json",
                        },
                    },
                    heading="Released ok", plan_text="- [ ] Step 1\n",
                    extra_files={"receipt.json": json.dumps(released) + "\n"},
                )
                _write_track(
                    c2, "fail_ok_20261226",
                    {
                        "track_id": "fail_ok_20261226", "status": "in_progress",
                        "created_at": "2026-12-26", "updated_at": "2026-12-26",
                        "publication_profile": {
                            "profile": "continuous-publication-v1", "enabled": True,
                            "receipt_path": "conductor/tracks/fail_ok_20261226/receipt.json",
                        },
                    },
                    heading="Failed ok", plan_text="- [ ] Step 1\n",
                    extra_files={"receipt.json": json.dumps(failed) + "\n"},
                )
                ok2 = scv.audit_conductor(c2, use_tracks_md=False, repo_root=root2)
                self.assertTrue(ok2.ok, ok2.findings)


if __name__ == "__main__":
    unittest.main()
