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
            mp.WORKFLOW: "3cab486286f5f20d0b8fed27f3e288d6fa8f213363ff5835ddcf0bd25d073929",
            mp.EVENTS: "475de238b3240be4a0d1ef31b7ab00c203414ed9a01a46b929f055e6cd433870",
        })
        jobs = ("alint codecov community conductor conflicts coverage dependency-policy dependency-review intake lock-inventory "
                "mutation opengrep policy privacy scorecard universal-health zizmor").split()
        for event, expected in {
            "pull_request": "9c57975ebe32524e28820210f3ebdf2f20575a269462d20aa7eeec6eb003d7b7",
            "merge_group": "8215471871d2ce9379fbbf17ec5846495f165df77303add6c68b86b964f72c53",
            "push": "98e1b8dd558ad057e8d7a6a937ec38fa892cea6f145804634e63fced226a9e9d",
            "schedule": "0bc63404edc740c92904112728f21ae8c04d2d345a7c80ad984592741b122f76",
            "workflow_dispatch": "99acb3ba9bdb876f354bb5143df375e6544306d210d7b79946a74a0022f50224",
        }.items():
            report = mp.receipt(self.repo, self.pin, "a"*40, {k: {"result": "skipped"} for k in jobs}, event, 7, 2)
            self.assertEqual(hashlib.sha256(json.dumps(report, sort_keys=True).encode()).hexdigest(), expected)

    def test_cosign_release_is_managed(self):
        for repo in mp.PROFILE["consumers"]:
            with self.subTest(repo=repo):
                files = mp.render(repo, self.pin)
                current = files[mp.WORKFLOW]
                self.assertEqual(current.count(b"cosign-release: v3.1.7\n"), 1)
                stale = current.replace(b"cosign-release: v3.1.7", b"cosign-release: v3.1.4")
                self.assertEqual(mp.drift({**files, mp.WORKFLOW: stale}, files), [mp.WORKFLOW])

    def test_immutable_markdown_requires_explicit_profile_selection(self):
        policy = mp.PROFILE["consumers"][self.repo]
        selected = b"          reviewed-immutable-markdown: '.github/health-immutable-markdown.json'\n"
        self.assertEqual(self.files[mp.WORKFLOW].count(selected), 1)
        self.assertNotIn(b"reviewed-immutable-markdown", self.files[mp.EVENTS])
        with patch.dict(policy):
            del policy["reviewed_immutable_markdown"]
            previous = self.files[mp.WORKFLOW].replace(selected, b"")
            self.assertEqual(mp.render(self.repo, self.pin)[mp.WORKFLOW], previous)
            policy["reviewed_immutable_markdown"] = False
            self.assertEqual(mp.render(self.repo, self.pin)[mp.WORKFLOW], previous)
            for value in (1, None, "false", "../other.json"):
                with self.subTest(value=value), self.assertRaisesRegex(ValueError, "immutable Markdown"):
                    policy["reviewed_immutable_markdown"] = value
                    mp.render(self.repo, self.pin)

    def test_opengrep_reviewed_findings_requires_explicit_boolean_selection(self):
        policy = mp.PROFILE["consumers"][self.repo]
        selected = b"      reviewed_findings: '.github/opengrep-reviewed-findings.json'\n"
        self.assertIs(policy.get("reviewed_opengrep_findings"), True)
        self.assertEqual(self.files[mp.WORKFLOW].count(selected), 1)
        previous = {**self.files, mp.WORKFLOW: self.files[mp.WORKFLOW].replace(selected, b"")}
        with patch.dict(policy):
            del policy["reviewed_opengrep_findings"]
            self.assertEqual(mp.render(self.repo, self.pin), previous)
            policy["reviewed_opengrep_findings"] = False
            self.assertEqual(mp.render(self.repo, self.pin), previous)
            for value in (1, 0, None, "true", "false", "../other.json", [], {}):
                with self.subTest(value=value), self.assertRaisesRegex(ValueError, "OpenGrep"):
                    policy["reviewed_opengrep_findings"] = value
                    mp.render(self.repo, self.pin)
        self.assertEqual(mp.render(self.repo, self.pin), self.files)

    def test_opengrep_reviewed_findings_preserves_scan_and_other_consumers(self):
        import yaml

        workflow = yaml.load(self.files[mp.WORKFLOW], Loader=yaml.BaseLoader)
        job = workflow["jobs"]["opengrep"]
        self.assertEqual(job["with"], {"source_path": "tools",
                                     "reviewed_findings": ".github/opengrep-reviewed-findings.json"})
        self.assertEqual(job["uses"],
                         mp.PRODUCER + "/.github/workflows/reusable-opengrep-sast.yml@" + self.pin)
        self.assertEqual(set(job), {"if", "uses", "with"})
        self.assertEqual(job["if"],
                         "github.repository == 'edithatogo/digitalequity' && github.ref == 'refs/heads/main' && "
                         "(github.event_name == 'schedule' || github.event_name == 'workflow_dispatch')")
        other = dict(mp.PROFILE["consumers"][self.repo])
        other.pop("reviewed_opengrep_findings", None)
        with patch.dict(mp.PROFILE["consumers"], {"edithatogo/synthetic": other}):
            files = mp.render("edithatogo/synthetic", self.pin)
            default = yaml.load(files[mp.WORKFLOW], Loader=yaml.BaseLoader)["jobs"]["opengrep"]
            self.assertEqual(default["with"], {"source_path": "tools"})
            self.assertNotIn(b"reviewed_findings", files[mp.EVENTS])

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

    def test_digital_equity_reviewed_node26_callers_remain_observation_only(self):
        policy = mp.PROFILE["consumers"][self.repo]
        self.assertIs(policy["startup_retry_qualified"], False)
        self.assertEqual([(w["workflow_id"], w["workflow_path"], w["workflow_sha"]) for w in policy["workflows"]], [
            (454472051, ".github/workflows/contracts.yml", "87a3895270192ebdc2240cc84568aec44d87e68d"),
            (455072326, ".github/workflows/outcomes-estimator.yml", "faeeda0a531d6e7b30c79cde29941d00dcaf3ca6"),
        ])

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

    def assert_managed_python_runtime(self, files):
        import re
        import yaml
        checked = set()
        for name, content in files.items():
            for job, body in yaml.load(content, Loader=yaml.BaseLoader)["jobs"].items():
                versions = []
                verified = False
                guard_id = None
                for step in body.get("steps", []):
                    if step.get("uses", "").startswith("actions/setup-python@"):
                        versions.append(step["with"]["python-version"])
                        verified = False
                    script = step.get("run", "")
                    if not re.search(r"\bpython(?:3)?\b", script):
                        continue
                    self.assertEqual(versions, ["3.15.1"], (name, job))
                    self.assertNotRegex(script, r"\bpython3\b", (name, job))
                    if "sys.version_info[:3] != (3, 15, 1)" in script:
                        self.assertIn("sys.exit", script)
                        self.assertNotIn("continue-on-error", step)
                        verified = True
                        guard_id = step.get("id")
                    else:
                        self.assertTrue(verified, "Python workload precedes runtime guard")
                        if "always()" in step.get("if", ""):
                            self.assertEqual(guard_id, "runtime")
                            self.assertEqual(step["if"],
                                             "always() && steps.runtime.outcome == 'success'",
                                             "Python workload bypasses runtime guard")
                        checked.add(job)
        self.assertEqual(checked, {"policy", "intake", "mutation", "evidence",
                                   "label", "observe-startup", "startup"})

    def test_all_python_jobs_use_the_managed_runtime_before_any_script(self):
        self.assert_managed_python_runtime(self.files)

    def test_intake_runtime_refusals_detect_bypassed_or_late_guards(self):
        import yaml
        for name in ("Assess open issues", "Audit inactive branches without pruning"):
            with self.subTest(step=name):
                workflow = yaml.load(self.files[mp.WORKFLOW], Loader=yaml.BaseLoader)
                step = next(s for s in workflow["jobs"]["intake"]["steps"]
                            if s.get("name") == name)
                step["if"] = "always()"
                with self.assertRaisesRegex(AssertionError, "bypasses runtime guard"):
                    self.assert_managed_python_runtime(
                        {**self.files, mp.WORKFLOW: json.dumps(workflow).encode()})
        workflow = yaml.load(self.files[mp.WORKFLOW], Loader=yaml.BaseLoader)
        steps = workflow["jobs"]["intake"]["steps"]
        workload = next(s for s in steps if s.get("name") == "Inspect PRs without running PR code")
        steps.remove(workload)
        guard = next(i for i, s in enumerate(steps) if s.get("id") == "runtime")
        steps.insert(guard, workload)
        with self.assertRaisesRegex(AssertionError, "precedes runtime guard"):
            self.assert_managed_python_runtime(
                {**self.files, mp.WORKFLOW: json.dumps(workflow).encode()})

    def test_intake_failure_paths_cannot_run_on_an_unverified_interpreter(self):
        import yaml

        steps = yaml.load(self.files[mp.WORKFLOW], Loader=yaml.BaseLoader)["jobs"]["intake"]["steps"]
        probe = next(step for step in steps if "sys.version_info" in step.get("run", ""))
        self.assertEqual(probe.get("id"), "runtime")
        self.assertNotIn("if", probe)
        self.assertNotIn("continue-on-error", probe)
        guarded = {"Assess open issues", "Audit inactive branches without pruning"}
        conditional = {
            step["name"]: step["if"] for step in steps
            if "if" in step and "python" in step.get("run", "")
        }
        self.assertEqual(conditional, {
            name: "always() && steps.runtime.outcome == 'success'" for name in guarded
        })
        uploads = [s for s in steps if s.get("uses", "").startswith("actions/upload-artifact@")]
        self.assertEqual([s.get("if") for s in uploads], ["always()"])

    def test_reusable_analysis_uses_a_verified_private_interpreter(self):
        import os
        import subprocess
        import sys
        import yaml

        workflow = yaml.safe_load((mp.ROOT / ".github/workflows/reusable-opengrep-sast.yml").read_text())
        steps = workflow["jobs"]["opengrep"]["steps"]
        with tempfile.TemporaryDirectory() as temp:
            setup = [i for i, s in enumerate(steps) if s.get("uses", "").startswith("actions/setup-python@")]
            self.assertEqual(len(setup), 1)
            index, = setup
            self.assertEqual(steps[index]["with"]["python-version"], "3.15.1")
            self.assertFalse(any("python" in s.get("run", "") for s in steps[:index]))
            prepare = steps[index + 1]
            self.assertNotIn("continue-on-error", prepare)
            self.assertNotIn("if", prepare)
            self.assertIn("sys.version_info[:3] != (3, 15, 1)", prepare["run"])
            self.assertNotIn("assert ", prepare["run"])
            root = Path(temp)
            paths = root / "paths"
            env = dict(os.environ, PATH=str(Path(sys.executable).parent) + os.pathsep + os.environ["PATH"],
                       GITHUB_PATH=str(paths), RUNNER_TEMP=str(root))
            subprocess.run(["bash", "--noprofile", "--norc", "-ec", prepare["run"]],
                           check=True, cwd=root, env=env, timeout=25)
            (folder,) = paths.read_text().splitlines()
            self.assertTrue(Path(folder).resolve().is_relative_to(root.resolve()))
            probe = "import sys; print(sys.version_info[:3], sys.prefix != sys.base_prefix)"
            for command in ("python", "python3"):
                self.assertEqual(subprocess.check_output(
                    [command, "-I", "-c", probe], env=dict(env, PATH=folder), cwd=root,
                    text=True, timeout=10).strip(), "(3, 15, 1) True")

    def test_composite_interpreters_are_private_to_their_own_step(self):
        import os
        import subprocess
        import sys
        import yaml

        # Exercise the actual shell and a local interpreter probe. These cases
        # do not consume any inventory, fetch tools or contact a remote service.
        cases = (
            ("cargo-lock-sbom", "CARGO_INVENTORY_ACTION_PATH", "cargo_lock_sbom.py"),
            ("grype-scan", "SCANNER_ACTION_PATH", "grype_scan.py"),
        )
        for name, base, entry in cases:
            with self.subTest(action=name), tempfile.TemporaryDirectory(prefix="local runtime ") as temp:
                repo = Path(temp)
                action = Path(".github/actions") / name
                (repo / action).mkdir(parents=True)
                steps = yaml.safe_load((mp.ROOT / action / "action.yml").read_text())["runs"]["steps"]
                setup, = [s for s in steps if s.get("uses", "").startswith("actions/setup-python@")]
                self.assertIs(steps[0], setup)
                self.assertEqual(setup["with"]["python-version"], "3.15.1")
                commands = [s for s in steps if "run" in s]
                self.assertEqual(len(commands), 1)
                step = commands[0]
                self.assertIs(steps[1], step)
                self.assertNotIn("if", step)
                self.assertNotIn("continue-on-error", step)
                command = step["run"]
                self.assertNotIn("assert ", command)
                self.assertNotIn("GITHUB_PATH", command)
                self.assertNotIn("GITHUB_ENV", command)
                self.assertIn("sys.version_info[:3] != (3, 15, 1)", command)
                path_file = repo / "path"
                path_file.write_text("original\n")
                env = dict(os.environ, PATH=str(Path(sys.executable).parent) + os.pathsep + os.environ["PATH"],
                           GITHUB_PATH=str(path_file), RUNNER_TEMP=temp)
                env.update(dict.fromkeys(step["env"], ""))
                env.update({base: str(repo / action), "SCAN_UPLOAD": "false"})
                (repo / "scripts").mkdir()
                (repo / "scripts" / entry).write_text(
                    "import json, sys\n"
                    "print(json.dumps([sys.version_info[:3], sys.prefix, sys.prefix != sys.base_prefix, "
                    "sys.flags.isolated, sys.dont_write_bytecode]))\n"
                )

                def run(script):
                    return subprocess.run(["bash", "--noprofile", "--norc", "-ec", script],
                                          env=env, cwd=repo, text=True, capture_output=True, timeout=25)

                ok = run(command)
                self.assertEqual(ok.returncode, 0, ok.stderr)
                version, prefix, private, isolated, no_cache = json.loads(ok.stdout)
                self.assertEqual((version, private, isolated, no_cache), ([3, 15, 1], True, 1, True))
                self.assertEqual(Path(prefix).resolve().parent, repo.resolve())
                self.assertEqual(path_file.read_text(), "original\n")
                wrong = run(command.replace("!= (3, 15, 1)", "!= (3, 15, 0)"))
                self.assertEqual(wrong.returncode, 1, wrong.stderr)
                self.assertEqual(wrong.stdout, "")
                self.assertEqual(path_file.read_text(), "original\n")

    def test_mismatched_analysis_runtime_does_not_publish_a_path(self):
        import os
        import subprocess
        import sys
        import yaml

        workflow = yaml.safe_load((mp.ROOT / ".github/workflows/reusable-opengrep-sast.yml").read_text())
        checked = [s["run"] for s in workflow["jobs"]["opengrep"]["steps"] if "GITHUB_PATH" in s.get("run", "")]
        self.assertEqual(len(checked), 1)
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            paths = root / "paths"
            program = checked[0].replace("!= (3, 15, 1)", "!= (3, 15, 0)")
            self.assertNotEqual(checked[0], program)
            env = dict(os.environ, PATH=str(Path(sys.executable).parent) + os.pathsep + os.environ["PATH"],
                       GITHUB_PATH=str(paths), RUNNER_TEMP=str(root))
            result = subprocess.run(["bash", "-ec", program], cwd=root, env=env, timeout=25)
            self.assertEqual(result.returncode, 1)
            (interpreter,) = root.glob("standards-python.*/bin/python3")
            self.assertTrue(interpreter.is_file())
            self.assertEqual(subprocess.check_output(
                [str(interpreter), "-I", "-c", "import sys; print(sys.version_info[:3], sys.prefix != sys.base_prefix)"],
                cwd=root, text=True, timeout=10).strip(), "(3, 15, 1) True")
            self.assertFalse(paths.exists())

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

    def test_event_receipts_are_bounded_and_preserve_operation_failure(self):
        import yaml
        jobs = yaml.load(self.files[mp.EVENTS], Loader=yaml.BaseLoader)["jobs"]
        for name, job in jobs.items():
            with self.subTest(job=name):
                commands = [step for step in job["steps"]
                            if "maintenance_event_receipt.py" in step.get("run", "")]
                self.assertEqual(len(commands), 1)
                self.assertIn("--job " + name + " --pin " + self.pin, commands[0]["run"])
                self.assertIn("set -euo pipefail", commands[0]["run"])
                self.assertIn("umask 077", commands[0]["run"])
                self.assertNotIn("continue-on-error", commands[0])
                self.assertNotIn("--json-out", str(job))
                self.assertNotIn("--markdown-out", str(job))
                uploads = [step for step in job["steps"]
                           if step.get("uses", "").startswith("actions/upload-artifact@")]
                self.assertEqual(len(uploads), 1)
                self.assertEqual(uploads[0]["if"], "always()")
                expected = "${{ runner.temp }}/maintenance-event-" + name + ".json"
                self.assertEqual(uploads[0]["with"]["path"], expected)
                self.assertEqual(uploads[0]["with"]["retention-days"], "14")
                self.assertEqual(uploads[0]["with"]["if-no-files-found"], "error")
        self.assertIn("MAINTENANCE_CI_RETRY_ENABLED == 'true' && false", jobs["startup"]["if"])

    def test_failed_or_skipped_job_is_never_green_evidence(self):
        import yaml
        names = yaml.load(self.files[mp.WORKFLOW], Loader=yaml.BaseLoader)["jobs"]["evidence"]["needs"]
        needs = {name: {"result": "success"} for name in names}
        needs["intake"]["result"] = "failure"
        needs["privacy"]["result"] = "skipped"
        needs["codecov"]["result"] = "skipped"
        needs["dependency-review"]["result"] = "skipped"
        report = mp.receipt(self.repo, self.pin, "a"*40, needs, "schedule", "1", "2")
        self.assertEqual(report["unexpected_skips"], ["privacy"])
        self.assertEqual(report["expected_skips"], ["codecov", "dependency-review"])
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

    def test_new_exact_caller_blobs_remain_read_only_and_reject_superseded_versions(self):
        superseded = {
            454472051: "0c37919d904d95f18faf4350a75d2e1dfb4c99d3",
            455072326: "eb895446da2fc8f46440bbcd73f816a78056073a",
        }
        profile = mp.PROFILE["consumers"][self.env["GITHUB_REPOSITORY"]]
        self.assertIs(profile["startup_retry_qualified"], False)
        for workflow in profile["workflows"]:
            with self.subTest(workflow=workflow["workflow_id"]):
                self.target = workflow
                self.env["TARGET_WORKFLOW_ID"] = str(workflow["workflow_id"])
                self.run_data["workflow_id"] = workflow["workflow_id"]
                self.run_data["path"] = workflow["workflow_path"]
                self.blob = workflow["workflow_sha"]
                self.assertEqual(self.evaluate(), "eligible_observe_only")
                self.blob = superseded[workflow["workflow_id"]]
                self.assertEqual(self.evaluate(), "held_unreviewed_workflow")
                self.assertFalse(self.posts)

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
        from test_maintenance_inventory import registry_entry, row
        repo = next(iter(SOURCES))
        meta = row(repo)
        target = dict(registry_entry(), repository=repo)
        rows = [{"name": name, "path": ".github/workflows/" + name, "type": "file", "sha": blob}
                for name, blob in SOURCES[repo].items()]

        def read():
            branch = {"name": "main", "commit": {"sha": "a"*40}}
            values = iter((meta, branch, rows, branch, meta))
            return observe(lambda path: next(values), target)

        self.assertEqual(read()["baseline_changes"], [])
        rows.pop()
        self.assertEqual(len(read()["baseline_changes"]), 1)
        rows.extend(rows)
        self.assertEqual(read()["state"], "unknown")
        self.assertEqual(len(read()["target_sha256"]), 64)
        meta["private"] = True
        self.assertEqual(read()["state"], "out_of_scope")
        self.assertEqual(observe(lambda path: None, target)["state"], "unknown")
