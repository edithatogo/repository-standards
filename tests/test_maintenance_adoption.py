"""Synthetic public contracts; never use a credential or a live target."""
from copy import deepcopy
from contextlib import redirect_stderr, redirect_stdout
from datetime import date
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import yaml

import maintenance_capabilities as mc
import maintenance_adoption as adoption


def tree(files):
    import hashlib
    return [{"path": path, "mode": "100644", "type": "blob",
             "sha": hashlib.sha1(f"blob {len(data)}\0".encode() + data, usedforsecurity=False).hexdigest()}
            for path, data in sorted(files.items())]


class ConsumerTests(unittest.TestCase):
    def setUp(self):
        self.docs = mc.load("examples/maintenance/docs.json")
        self.entry = {"repository": "edithatogo/paper", "profile": "typst"}

    def test_untrusted_declaration(self):
        raw = mc.canonical(self.docs)
        for candidate in [b'{"schema_version":1,' + raw[1:], raw.replace(b"a"*40, b"main"),
                          raw.replace(b"a"*40, b"b"*40), mc.canonical({**self.docs, "permissions": {}}),
                          mc.canonical({**self.docs, "parameters": {"run": "make"}}),
                          mc.canonical({**self.docs, "capabilities": ["rust-v1"]})]:
            with self.subTest(raw=candidate), self.assertRaises(ValueError):
                adoption.bind(self.entry, [], {}, candidate, approved={"a"*40})

    def test_local_verify_is_not_replaced_and_helpers_still_need_controls(self):
        raw = mc.canonical(mc.load("examples/maintenance/research.json"))
        files = {"paper/main.typ": b"", "src/analysis.py": b"", "Makefile": b"verify:",
                 ".github/workflows/paper.yml": b"run: make verify"}
        items = tree(files)
        equivalent = {"typst-build": {"id": 31, "path": items[0]["path"], "blob": items[0]["sha"], "jobs": ["verify"]}}
        binding = adoption.bind(self.entry, items, files, raw, approved={"a"*40}, local=equivalent)
        self.assertNotIn("typst-build", binding.jobs)
        self.assertIn("python-test", binding.jobs)
        self.assertEqual(binding.blockers, ["missing_verification_receipt", "missing_deterministic_seed"])
        items[0]["sha"] = "0"*40
        self.assertIn("unproven_local:typst-build", adoption.bind(
            self.entry, items, files, raw, approved={"a"*40}, local=equivalent).blockers)

    def test_render_and_receipt_share_the_actual_job_contract(self):
        request = {**self.docs, "capabilities": [*self.docs["capabilities"], "privacy", "coverage"]}
        binding = adoption.bind(self.entry, [], {}, mc.canonical(request), approved={"a"*40})
        output = adoption.profile.render(binding.repository, binding.producer, binding=binding, branch="trunk")
        with tempfile.TemporaryDirectory() as directory:
            dest = Path(directory) / "out"
            adoption.profile.write_fresh(dest, output)
            self.assertFalse(adoption.profile.drift(dest, output))
            with self.assertRaises(FileExistsError):
                adoption.profile.write_fresh(dest, output)
        flow = yaml.load(output[mc.managed_path("managed_caller")], Loader=yaml.BaseLoader)
        self.assertEqual(set(binding.jobs), set(flow["jobs"]))
        self.assertEqual(flow["on"]["push"]["branches"], ["trunk"])
        self.assertEqual(flow["permissions"], {"contents": "read"})
        for name, job in flow["jobs"].items():
            self.assertEqual("id-token" in job.get("permissions", {}), name == "coverage")
            for step in [job, *job.get("steps", [])]:
                if "uses" in step:
                    self.assertRegex(step["uses"], r"@[0-9a-f]{40}$")
        needs = {name: {"result": "success"} for name in binding.jobs}
        needs["coverage"]["result"] = "skipped"
        for event in ("merge_group", "push", "pull_request", "workflow_dispatch"):
            result = adoption.profile.receipt(binding.repository, binding.producer, "b"*40, needs, event, 7, 1,
                                              binding=binding, branch="trunk")
            self.assertEqual(result["all_passed"], event != "push")
        lane = (mc.ROOT / ".github/workflows/python-test.yml").read_text()
        self.assertNotIn("id-token", lane)
        self.assertNotIn("coverage", lane)

    def test_existing_v1_only(self):
        repo, spec = next(iter(adoption.profile.PROFILE["consumers"].items()))
        entry = {"repository": repo, "repository_id": spec["repository_id"], "profile": "rust", "visibility": "public"}
        self.assertEqual(list(adoption.bind(entry, [], {}, None, approved={"a"*40}).modules), ["rust-v1"])
        with self.assertRaises(ValueError):
            adoption.bind(entry, [], {}, mc.canonical(self.docs), approved={"a"*40})



class ResolverTests(unittest.TestCase):
    def test_order_policy_narrowing_and_exceptions(self):
        modules = mc.resolve(profile="documentation", required=["privacy"], disabled=["renovate"],
                             today=date(2026, 1, 2), exceptions={"docs-ci": "2026-01-03", "privacy": "2027-02-03"})
        self.assertEqual(set(modules), {"central-observation", "community", "privacy"})
        self.assertIn("docs-ci", mc.resolve(profile="documentation", exceptions={"docs-ci": "2000-01-01"}))
        modules = mc.resolve(selected=["verified-closure", "coverage"])
        self.assertLess(list(modules).index("python-test"), list(modules).index("coverage"))
        self.assertIn("conductor-repair", modules)
        self.assertNotIn("id-token", modules["python-test"]["permissions"])
        with self.assertRaises(ValueError):
            mc.resolve(selected=["coverage"], disabled=["python-test"])
        with self.assertRaises(ValueError):
            mc.resolve(selected=["rust-v1"])

    def test_bad_catalogs_even_for_unused_modules(self):
        for change in [{"dependencies": ["coverage"]}, {"dependencies": ["missing"]},
                       {"version": 2}, {"run": "oops"}, {"permissions": {"id-token": "write"}}]:
            bad = deepcopy(mc.CATALOG)
            bad["modules"]["python-test"].update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                mc.resolve(profile="documentation", catalog=bad)
        with self.assertRaises(ValueError):
            mc.resolve(selected=["typst-build", "latex-build"],
                       parameters={"typst-build": {"root": "doc.typ"}, "latex-build": {"root": "doc.tex"}})

    def test_only_literal_paths(self):
        for path in ["../main.typ", "a//b.typ", "-f.typ", "a$(id).typ", "a.typ\n", "a.typ;exit", "a.tex"]:
            with self.subTest(path=path), self.assertRaises(ValueError):
                mc.resolve(selected=["typst-build"], parameters={"typst-build": {"root": path}})
        self.assertIn("typst-build", mc.resolve(profile="research",
                                               parameters={"typst-build": {"root": "paper/main.typ"}}))


class ObserverCLISourceTests(unittest.TestCase):
    """A received HEAD cannot qualify uncommitted producer code."""

    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.git("init", "-q")
        (self.root / "producer.py").write_text("received = True\n")
        (self.root / ".gitignore").write_text("cache/\n")
        self.git("add", ".")
        self.git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                 "-c", "commit.gpgsign=false", "commit", "-qm", "received fixture")
        self.pin = self.git("rev-parse", "HEAD").strip()

    def git(self, *args):
        return subprocess.check_output(["git", "-C", str(self.root), *args], text=True)

    def invoke(self, mode="plan", component="pr-observer"):
        output, errors = io.StringIO(), io.StringIO()
        args = [mode, "--component", component, "--target", "edithatogo/pelican-bench"]
        if mode == "render":
            args += ["--output", str(self.root / "candidate")]
        report = {"files": {}, "managed_drift": [], "blockers": [],
                  "receipt": {"all_passed": True}}
        with (patch.object(mc, "ROOT", self.root),
              patch.dict(os.environ, {"GH_TOKEN": "synthetic-read-only"}),
              patch.object(adoption.inventory, "_build_client") as build,
              patch.object(adoption, "run", return_value={"reports": [report]}) as run,
              redirect_stdout(output), redirect_stderr(errors)):
            status = adoption.main(args)
        return status, json.loads(output.getvalue()), build, run

    def test_clean_checkout_and_ignored_runtime_cache_are_accepted(self):
        (self.root / "cache").mkdir()
        (self.root / "cache/runtime").write_text("local cache\n")
        status, result, build, run = self.invoke()
        self.assertEqual(status, 0)
        self.assertIn("reports", result)
        build.assert_called_once()
        self.assertEqual(run.call_args.args[2], self.pin)

    def test_uncommitted_producer_is_held_before_metadata_or_rendering(self):
        for dirty in ("tracked", "staged", "untracked"):
            for mode in ("plan", "render", "check", "receipt"):
                with self.subTest(dirty=dirty, mode=mode):
                    self.git("reset", "--hard", "-q", "HEAD")
                    extra = self.root / "unreceived.py"
                    extra.unlink(missing_ok=True)
                    if dirty == "untracked":
                        extra.write_text("unreceived = True\n")
                    else:
                        (self.root / "producer.py").write_text("received = False\n")
                        if dirty == "staged":
                            self.git("add", "producer.py")
                    status, result, build, run = self.invoke(mode)
                    self.assertEqual(status, 2)
                    self.assertEqual(result, {"blockers": ["producer_checkout_dirty"],
                                              "write_authorized": False})
                    build.assert_not_called()
                    run.assert_not_called()
                    self.assertFalse((self.root / "candidate").exists())

    def test_cumulative_mode_keeps_its_existing_local_checkout_contract(self):
        (self.root / "producer.py").write_text("local change\n")
        status, result, _, run = self.invoke(component="cumulative")
        self.assertEqual(status, 0)
        self.assertIn("reports", result)
        run.assert_called_once()
