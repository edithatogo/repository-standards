"""Public, synthetic cases for cumulative caller generation and evidence."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import maintenance_profile as mp


class ProfileTests(unittest.TestCase):
    def setUp(self):
        self.repo = "edithatogo/digitalequity"
        self.pin = "b" * 40
        self.files = mp.render(self.repo, self.pin)

    def test_v1_golden_bytes_and_event_receipts(self):
        self.assertEqual({path: hashlib.sha256(data).hexdigest() for path, data in self.files.items()}, {
            mp.WORKFLOW: "6ec817552197877351809b39a54d1561240898c201b9b72204c7cdbf14631c6f",
            mp.EVENTS: "7d4c501fd89f0351939a30b0ff5d3ed6f8f88a45b8becccb5d49ca058beee4b1",
        })
        jobs = ("alint codecov community conductor conflicts coverage dependency-policy intake lock-inventory "
                "mutation opengrep policy privacy scorecard universal-health zizmor").split()
        for event, expected in {
            "pull_request": "6c09f21cb0a2001c5b635167b14c0d53b72bf85aefb6564ff2bbed465b697601",
            "merge_group": "5f7f10e126601737bceee258206b717a5c216413b4498a400504b227e3860ba2",
            "push": "8fb7d2a39dc65f2f7d878fcfa3fd468b4db472f63937ceb7a58fdce874dd12f2",
            "schedule": "897b9002adaad4d592fe9345327226cd9e4cba8a25ac7670ca8bb8e7d6cdfb2b",
            "workflow_dispatch": "c45fe82e40933284d77076bc566b18d59c2de0eb4f46d6285d9230c9b0bc091a",
        }.items():
            report = mp.receipt(self.repo, self.pin, "a"*40, {k: {"result": "skipped"} for k in jobs}, event, 7, 2)
            self.assertEqual(hashlib.sha256(json.dumps(report, sort_keys=True).encode()).hexdigest(), expected)

    def test_v1_cli(self):
        import contextlib
        import io
        base = ["maintenance_profile.py", "--repo", self.repo, "--pin", self.pin]
        with tempfile.TemporaryDirectory() as directory:
            dest = Path(directory) / "out"
            with patch("sys.argv", [*base, "--output", str(dest)]):
                self.assertEqual(mp.main(), 0)
                with self.assertRaises(FileExistsError):
                    mp.main()
            with patch("sys.argv", [*base, "--check", str(dest)]), \
                    patch.object(mp.subprocess, "check_output", return_value=self.pin), \
                    contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(mp.main(), 0)
                self.assertEqual(json.loads(out.getvalue()), {"producer": self.pin, "managed_drift": []})
                (dest / mp.EVENTS).unlink()
                self.assertEqual(mp.main(), 1)

    def test_unenrolled_target_and_mutable_revision_refused(self):
        for repo, pin in [("owner/other", self.pin), (self.repo, "main"), (self.repo, self.pin + "\n")]:
            with self.assertRaises(ValueError):
                mp.render(repo, pin)

    def test_profile_is_bound_to_public_rust_consumers(self):
        registry = json.loads((mp.ROOT / "registry/repositories.json").read_bytes())["repositories"]
        entries = {record["repository"]: record for record in registry}
        for name, profile in mp.PROFILE["consumers"].items():
            self.assertEqual(entries[name]["repository_id"], profile["repository_id"])
            self.assertEqual(entries[name]["visibility"], "public")
            self.assertEqual(entries[name]["profile"], "rust")
            self.assertIs(profile["startup_retry_qualified"], False)
            for workflow in profile["workflows"]:
                self.assertRegex(workflow["workflow_sha"], r"^[a-f0-9]{40}$")

    def test_exact_managed_files(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name, data in self.files.items():
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
            self.assertFalse(mp.drift(root, self.files))
            path.write_bytes(data + b"\n")
            self.assertEqual(mp.drift(root, self.files), [name])
            path.unlink()
            path.symlink_to(root / "missing")
            self.assertEqual(mp.drift(root, self.files), [name])

    def test_all_python_jobs_use_the_consumer_runtime_before_any_script(self):
        import re
        import yaml
        checked = set()
        for name, content in self.files.items():
            for job, body in yaml.load(content, Loader=yaml.BaseLoader)["jobs"].items():
                versions = []
                verified = False
                for step in body.get("steps", []):
                    if step.get("uses", "").startswith("actions/setup-python@"):
                        versions.append(step["with"]["python-version"])
                        verified = False
                    script = step.get("run", "")
                    if not re.search(r"\bpython(?:3)?\b", script):
                        continue
                    self.assertEqual(versions, ["3.15.1"], (name, job))
                    if "sys.version_info[:3] != (3, 15, 1)" in script:
                        self.assertIn("sys.exit", script)
                        verified = True
                    else:
                        self.assertTrue(verified, (name, job))
                        checked.add(job)
        self.assertEqual(checked, {"policy", "intake", "mutation", "evidence",
                                   "label", "observe-startup", "startup"})

    def test_independent_jobs_and_failure_preservation(self):
        import yaml
        class Unique(yaml.BaseLoader):
            def construct_mapping(self, node, deep=False):
                result = super().construct_mapping(node, deep)
                if len(result) != len(node.value):
                    raise ValueError("duplicate mapping key")
                return result
        workflows = [yaml.load(b, Loader=Unique) for b in self.files.values()]
        for workflow in workflows:
            self.assertEqual(workflow["permissions"], {"contents": "read"})
            for job in workflow["jobs"].values():
                self.assertNotIn("continue-on-error", job)
                for step in job.get("steps", []):
                    if "uses" in step:
                        self.assertRegex(step["uses"], r"@[0-9a-f]{40}$")
                    if "actions/checkout@" in step.get("uses", ""):
                        self.assertEqual(step["with"]["persist-credentials"], "false")
        jobs = workflows[0]["jobs"]
        self.assertEqual(set(jobs["evidence"]["needs"]), set(jobs) - {"evidence"})
        self.assertTrue({"coverage", "lock-inventory", "conflicts", "intake", "conductor",
                         "universal-health", "alint", "mutation", "privacy", "scorecard",
                         "policy", "codecov", "opengrep", "zizmor", "community"} <= set(jobs))
        self.assertNotIn("permissions", jobs["coverage"])
        self.assertEqual(jobs["codecov"]["permissions"]["id-token"], "write")
        self.assertNotIn("actions/checkout", str(jobs["codecov"]))
        for output in self.files.values():
            self.assertNotIn(b"secrets: inherit", output)
            for line in output.decode().splitlines():
                if "uses: edithatogo/" in line:
                    self.assertTrue(line.endswith("@" + self.pin))

    def test_event_jobs_never_run_candidate_source(self):
        import yaml
        jobs = yaml.load(self.files[mp.EVENTS], Loader=yaml.BaseLoader)["jobs"]
        for job in jobs.values():
            checkouts = [step["with"] for step in job["steps"] if "actions/checkout@" in step.get("uses", "")]
            self.assertEqual(len(checkouts), 1)
            self.assertEqual(checkouts[0]["repository"], "edithatogo/repository-standards")
            self.assertEqual(checkouts[0]["ref"], self.pin)
            self.assertNotIn("download-artifact", str(job))
            self.assertIn("refs/heads/main", job["if"])
            self.assertIn(self.repo, job["if"])

    def test_failed_or_skipped_job_is_never_green_evidence(self):
        import yaml
        names = yaml.load(self.files[mp.WORKFLOW], Loader=yaml.BaseLoader)["jobs"]["evidence"]["needs"]
        needs = {name: {"result": "success"} for name in names}
        needs["intake"]["result"] = "failure"
        needs["privacy"]["result"] = "skipped"
        needs["codecov"]["result"] = "skipped"
        report = mp.receipt(self.repo, self.pin, "a"*40, needs, "schedule", "1", "2")
        self.assertEqual(report["unexpected_skips"], ["privacy"])
        self.assertEqual(report["expected_skips"], ["codecov"])
        self.assertEqual(report["jobs"]["intake"], "failure")
        self.assertFalse(report["all_passed"])
        self.assertIn("release", report["external_gates"])
        for needs in ({}, {"a":{}}, {"a":{"result":"unknown"}}):
            with self.assertRaises(ValueError):
                mp.receipt(self.repo, self.pin, "a"*40, needs, "push", "1", "2")


class StartupTests(unittest.TestCase):
    def setUp(self):
        from datetime import UTC, datetime
        self.now = datetime(2026, 12, 18, 7, tzinfo=UTC)
        repo = "edithatogo/digitalequity"
        profile = mp.PROFILE["consumers"][repo]
        self.target = profile["workflows"][0]
        self.head = "c" * 40
        self.env = {"GITHUB_REPOSITORY": repo, "GITHUB_REPOSITORY_ID": str(profile["repository_id"]),
                    "GITHUB_EVENT_NAME": "workflow_run", "GITHUB_RUN_ATTEMPT": "1",
                    "GITHUB_SHA": self.head, "GITHUB_REF": "refs/heads/main",
                    "TARGET_WORKFLOW_ID": str(self.target["workflow_id"]), "TARGET_RUN_ID": "59"}
        self.repo = {"id": profile["repository_id"], "full_name": repo, "private": False, "default_branch": "main"}
        self.run_data = {"id": 59, "head_repository": self.repo, "repository": self.repo,
                         "head_branch": "main", "head_sha": self.head, "workflow_id": self.target["workflow_id"],
                         "path": self.target["workflow_path"], "run_attempt": 1, "event": "push",
                         "updated_at": "2026-12-18T06:59:00Z", "status": "completed", "conclusion": "startup_failure"}
        self.blob = self.target["workflow_sha"]
        self.posts = []
        self.jobs = {"total_count": 0, "jobs": []}

    def get(self, path):
        from copy import deepcopy
        prefix = "/repos/" + self.repo["full_name"]
        self.assertTrue(path.startswith(prefix))
        return deepcopy({
            "": self.repo, "/actions/runs/59": self.run_data,
            "/git/ref/heads/main": {"ref": "refs/heads/main", "object": {"type": "commit", "sha": self.head}},
            "/contents/" + self.target["workflow_path"] + "?ref=" + self.env["GITHUB_SHA"]:
                {"type": "file", "sha": self.blob, "path": self.target["workflow_path"]},
            "/actions/runs/59/attempts/1/jobs?per_page=1": self.jobs,
        }[path[len(prefix):]])

    def evaluate(self):
        from maintenance_startup import retry

        def post(path):
            self.posts.append(path)
            self.run_data.update(run_attempt=2, status="queued", conclusion=None)
            raise TimeoutError("lost acknowledgement")

        return retry(self.env, self.get, post, self.now)

    def test_single_request_read_back_after_ambiguous_post(self):
        self.assertEqual(self.evaluate(), "eligible_observe_only")
        self.env["RETRY_ENABLED"] = "true"
        profile = mp.PROFILE["consumers"][self.env["GITHUB_REPOSITORY"]]
        with patch.dict(profile, {"startup_retry_qualified": False}):
            self.assertEqual(self.evaluate(), "eligible_observe_only")
        with patch.dict(profile, {"startup_retry_qualified": True}):
            self.env["RETRY_ENABLED"] = "false"
            self.assertEqual(self.evaluate(), "eligible_observe_only")
            self.assertFalse(self.posts)
            self.env["RETRY_ENABLED"] = "true"
            self.assertEqual(self.evaluate(), "retry_observed")
        self.assertEqual(self.evaluate(), "waiting")
        self.assertEqual(self.posts, ["/repos/edithatogo/digitalequity/actions/runs/59/rerun"])

    def test_failed_test_pr_other_workflow_stale_attempt_or_private_never_retry(self):
        self.env["RETRY_ENABLED"] = "true"
        enrollment = patch.dict(mp.PROFILE["consumers"][self.env["GITHUB_REPOSITORY"]], {"startup_retry_qualified": True})
        enrollment.start()
        self.addCleanup(enrollment.stop)
        for row, field, value in [
                (self.run_data, "conclusion", "failure"), (self.run_data, "event", "pull_request"),
                (self.run_data, "event", "schedule"), (self.run_data, "run_attempt", 2),
                (self.run_data, "head_repository", {"id": 9}), (self.repo, "private", True),
                (self.env, "TARGET_WORKFLOW_ID", "0"), (self.env, "GITHUB_RUN_ATTEMPT", "2"),
                (self.env, "GITHUB_REF", "refs/heads/other"), (self.jobs, "total_count", 1)]:
            with self.subTest(field=field, value=value):
                saved, row[field] = row[field], value
                self.assertTrue(self.evaluate().startswith("held"))
                row[field] = saved
        self.blob = "e" * 40
        self.assertEqual(self.evaluate(), "held_unreviewed_workflow")
        self.head = "a" * 40
        self.assertEqual(self.evaluate(), "held_stale_main")
        self.assertFalse(self.posts)


class InventoryTests(unittest.TestCase):
    def test_rotation_covers_public_registry_only(self):
        from maintenance_inventory import select, SOURCES
        rows = [{"repository": "edithatogo/r" + str(i), "visibility": "public"} for i in range(47)]
        rows.append({"repository": "edithatogo/other", "visibility": "private"})
        selected = set().union(*(select(rows, i) for i in range(1, 4)))
        self.assertEqual(selected, {entry["repository"] for entry in rows[:-1]})
        self.assertEqual(select([{"repository": repo, "visibility": "private"} for repo in SOURCES], 1), [])

    def test_incomplete_and_changed_inputs_are_not_clean(self):
        from maintenance_inventory import observe, SOURCES
        repo = next(iter(SOURCES))
        meta = {"private": False, "full_name": repo, "fork": False, "archived": False,
                "disabled": False, "default_branch": "main"}
        rows = [{"name": name, "path": ".github/workflows/" + name, "type": "file", "sha": blob}
                for name, blob in SOURCES[repo].items()]

        def read():
            values = iter((meta, {"commit": {"sha": "a"*40}}, rows))
            return observe(lambda path: next(values), repo)

        self.assertEqual(read()["baseline_changes"], [])
        rows.pop()
        self.assertEqual(len(read()["baseline_changes"]), 1)
        rows.extend(rows)
        self.assertEqual(read()["state"], "unknown")
        self.assertEqual(len(read()["target_sha256"]), 64)
        meta["private"] = True
        self.assertEqual(read()["state"], "out_of_scope")
        self.assertEqual(observe(lambda path: None, repo)["state"], "unknown")
