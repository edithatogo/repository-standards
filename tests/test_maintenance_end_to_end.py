"""Disposable Git consumers and simulated GitHub only. Never execute fixture files."""
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import yaml

import maintenance_adoption as adoption
import maintenance_capabilities as mc
import maintenance_delivery as delivery
import maintenance_inventory as inventory
import maintenance_profile as profile
import maintenance_rollout as rollout
import maintenance_state as state
from test_community_bootstrap import GUIDES, FORM
from test_maintenance_delivery import Provider
from test_maintenance_inventory import registry_entry, provider, row
from test_maintenance_rollout import config
from test_maintenance_state import Git


class Consumer:
    def __init__(self, root, example):
        self.root = root
        self.git("init", "-q", "-b", "main")
        self.files = {"README.md": GUIDES["README.md"].encode(), "LICENSE": b"Existing licence text.\n"}
        self.entry = registry_entry()
        data = mc.load(f"examples/maintenance/{example}.json")
        if example == "research":
            self.entry["profile"] = "typst"
            self.files.update({"paper/main.typ": b"= Research\n",
                "src/analysis.py": b"raise RuntimeError('never execute')\n",
                "tests/test_analysis.py": b"raise RuntimeError('never execute')\n",
                "Makefile": b"verify:\n\tfalse\n", "verification-receipt.json": b"{}", "seed.txt": b"42"})
        self.config = config()
        self.rule = self.config["targets"][0]
        self.rule.update(capabilities=data["capabilities"], parameters=data.get("parameters", {}))
        self.remote = Git()
        self.database = state.Hosted(self.remote.store())
        guides = {k: v.encode() for k, v in GUIDES.items() if k in (
            "SECURITY.md", "ACCESSIBILITY.md", "CODE_OF_CONDUCT.md", "CONTRIBUTING.md", ".github/pull_request_template.md")}
        guides[".github/ISSUE_TEMPLATE/one.yml"] = FORM.encode()
        self.routes = provider(guides, row(inventory.DEFAULTS, inventory.DEFAULTS_ID))
        self.record(self.files)

    def git(self, *args):
        return subprocess.check_output(["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
            "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null", *args], cwd=self.root, text=True).strip()

    def record(self, changes):
        for name, content in changes.items():
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
        self.git("add", ".")
        self.git("commit", "-qm", "Synthetic integration")
        self.files.update(changes)
        self.revision = self.git("rev-parse", "HEAD")
        self.routes.update(provider(self.files, revision=self.revision, tree_id=self.git("rev-parse", "HEAD^{tree}")))

    def get(self, path):
        if path == "/users/edithatogo":
            return {"login": inventory.OWNER, "id": inventory.OWNER_ID, "public_repos": 1}
        if path.startswith("/users/edithatogo/repos?"):
            return [row()]
        return self.routes[path]

    def snapshot(self):
        _, states = inventory.discover(self.get, [self.entry])
        assert states[self.entry["repository"]] == "eligible"
        defaults = inventory.source(self.get, inventory.DEFAULTS, inventory.DEFAULTS_ID, "main", defaults=True)
        return inventory.inspect_target(self.get, self.entry, defaults)

    def observe(self):
        target = self.snapshot()
        receipt = adoption.receiving(self.get, self.config, self.rule, target, self.entry)
        observation = rollout.Observation(11, self.revision, target.tree, mc.digest(self.config),
                                           1000, frozenset().union(*rollout.GATES.values()), receipt)
        return dict(entry=self.entry, target=target, config=self.config, observation=observation, state="eligible", prs=())

    def received(self, saved, plan, *, retire=True):
        base = "/repos/" + self.entry["repository"]
        repo = {"id": 11}
        self.routes[base + "/pulls/7"] = {"number": 7, "merged": True, "state": "closed", "user": {"id": 23},
            "head": {"repo": repo, "sha": saved.head, "ref": delivery.PREFIX + saved.operation_key},
            "base": {"repo": repo, "ref": "main"}, "merge_commit_sha": self.revision}
        self.routes[base + "/git/commits/" + self.revision] = {"sha": self.revision, "tree": {"sha": saved.tree}}
        identity = dict(head_sha=self.revision, run_attempt=2, status="completed", conclusion="success")
        run = dict(identity, id=123, path=mc.managed_path("managed_caller"), head_branch="main",
                   repository=repo, head_repository=repo, event="push", workflow_id=51)
        self.routes[base + f"/actions/runs?event=push&head_sha={self.revision}&per_page=100"] = {
            "total_count": 1, "workflow_runs": [run]}
        self.routes[base + "/actions/runs/123"] = run
        jobs = [dict(identity, run_id=123, id=i+1, name=name) for i, name in enumerate(plan["verification"]["checks"])]
        self.jobs = {"total_count": len(jobs), "jobs": jobs}
        self.routes[base + "/actions/runs/123/attempts/2/jobs?per_page=100"] = self.jobs
        if not retire:
            return
        current = self.observe()
        active, _ = self.database.reservation()
        delivery.retire(self.database, active, self.get, current)


class EndToEndTests(unittest.TestCase):
    def exercise(self, example):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "project"
            root.mkdir()
            repo = Consumer(root, example)
            caller = mc.managed_path("managed_caller")
            decl = mc.managed_path("received_declaration")
            expected_jobs = {"docs-ci", "community"}
            if example == "research":
                expected_jobs.update({"python-test", "typst-build"})
            for i, revision in enumerate(["a"*40, "d"*40, "a"*40]):
                repo.config["producer"] = revision
                if i == 1:
                    pins = {name: "a"*40 for name in expected_jobs}
                    repo.config["revisions"][0]["pins"] = pins
                    repo.config["revisions"].append({"commit": revision, "pins": {**pins, "docs-ci": revision}})
                current = repo.observe()
                proposal = delivery.prepare(**current, now=1100)
                dest = Path(directory) / f"render-{i}"
                profile.write_fresh(dest, proposal.files)
                flow = yaml.load((dest / caller).read_bytes(), Loader=yaml.BaseLoader)
                self.assertEqual(flow["permissions"], {"contents": "read"})
                self.assertEqual(set(flow["on"]), {"pull_request", "push", "merge_group", "workflow_dispatch"})
                self.assertEqual(flow["on"]["push"]["branches"], ["main"])
                self.assertEqual(flow["jobs"]["docs-ci"]["uses"].split("@")[1], revision)
                self.assertEqual(flow["jobs"].keys(), expected_jobs)
                if not i:
                    first = proposal.files
                    if example == "research":
                        self.assertEqual(proposal.plan["verification"]["controls"],
                                         ["deterministic_seed", "harness", "verification_receipt"])
                else:
                    self.assertEqual(proposal.files.keys(), {decl, caller})
                for job in flow["jobs"].values():
                    self.assertNotIn("permissions", job)
                    for step in [job, *job.get("steps", [])]:
                        if "uses" in step:
                            self.assertRegex(step["uses"], r"@[a-f0-9]{40}$")
                fake = Provider(current)
                fake.remote = repo.remote
                saved = fake.publish()
                self.assertEqual(saved, fake.publish())
                self.assertEqual(fake.writes.count("/pulls"), 1)
                self.assertFalse(profile.drift(dest, fake.changes))
                repo.record(fake.changes)
                self.assertEqual(repo.git("rev-parse", "HEAD^{tree}"), saved.tree)
                repo.received(saved, proposal.plan)
                self.assertIsNone(delivery.prepare(now=1101, **repo.observe()))
                with patch.dict(repo.jobs, total_count=0), self.assertRaises(ValueError):
                    repo.observe()
                with patch.dict(repo.jobs["jobs"][0], run_attempt=1), self.assertRaises(ValueError):
                    repo.observe()
            self.assertEqual(profile.drift(root, first), [])
            for path, data in [(caller, first[caller] + b"# local edit"),
                               (decl, first[decl].replace(b"a"*40, b"f"*40)),
                               (decl, b'{"schema_version":1,' + first[decl][1:])]:
                with self.subTest(path=path), self.assertRaises(ValueError):
                    repo.record({**first, path: data})
                    repo.observe()

    def test_renovate_preservation_requires_review_not_managed_ownership(self):
        preset = mc.managed_path("preset_reference")
        for local in [preset, ".github/renovate.json5"]:
            with self.subTest(local=local), tempfile.TemporaryDirectory() as directory:
                repo = Consumer(Path(directory), "docs")
                original = b'{"extends":["config:recommended"]}'
                repo.record({local: original})
                with self.assertRaisesRegex(ValueError, "blocked_preview"):
                    delivery.prepare(now=1100, **repo.observe())
                repo.rule["local_renovate"] = dict(path=local, blob=repo.git("rev-parse", "HEAD:" + local))
                fake = Provider(repo.observe())
                fake.remote = repo.remote
                saved = fake.publish()
                self.assertNotIn(preset, fake.changes)
                repo.record(fake.changes)
                repo.received(saved, fake.plan)
                current = repo.observe()
                receipt = current["observation"].receipt
                self.assertNotIn(preset, receipt["managed_sha256"])
                self.assertEqual(receipt["local_renovate"], repo.rule["local_renovate"])
                self.assertIsNone(delivery.prepare(now=1100, **current))
                with patch.dict(receipt, local_renovate=None), self.assertRaises(ValueError):
                    delivery.prepare(now=1100, **current)
                pins = {"community": "a"*40, "docs-ci": "a"*40}
                repo.config["revisions"][0]["pins"] = pins
                repo.config["producer"] = "d"*40
                repo.config["revisions"].append({"commit": "d"*40, "pins": {**pins, "docs-ci": "d"*40}})
                update = delivery.prepare(now=1100, **repo.observe())
                self.assertEqual(set(update.files), {mc.managed_path("received_declaration"),
                                                     mc.managed_path("managed_caller")})
                self.assertEqual(repo.files[local], original)
                repo.record({local: b"{}"})
                with self.assertRaisesRegex(ValueError, "unreceived_render"):
                    repo.observe()

    def test_local_equivalent_must_pass_on_exact_push_attempt(self):
        with tempfile.TemporaryDirectory() as directory:
            repo = Consumer(Path(directory), "research")
            local = ".github/workflows/paper.yml"
            repo.record({local: b"run: make verify"})
            contract = dict(path=local, id=45, jobs=["verify"], blob=repo.git("rev-parse", "HEAD:" + local))
            repo.rule["local"] = {"typst-build": contract}
            fake = Provider(repo.observe())
            fake.remote = repo.remote
            saved = fake.publish()
            repo.record(fake.changes)
            repo.received(saved, fake.plan, retire=False)
            root = "/repos/edithatogo/paper/actions"
            jobs = repo.jobs["jobs"]
            job, = [j for j in jobs if j["name"] == "verify"]
            jobs.remove(job)
            repo.jobs["total_count"] = len(jobs)
            with self.assertRaises((KeyError, ValueError)):
                repo.observe()
            run = dict(repo.routes[root + "/runs/123"], id=124, workflow_id=45, path=local, run_number=1)
            runs = repo.routes[root + f"/runs?event=push&head_sha={repo.revision}&per_page=100"]
            runs.update(total_count=2, workflow_runs=[*runs["workflow_runs"], run])
            repo.routes[root + f"/runs?head_sha={repo.revision}&event=push&per_page=100"] = runs
            repo.routes[root + "/workflows/45"] = dict(path=local, id=45, state="active")
            job.update(run_id=124)
            repo.routes[root + "/runs/124/attempts/2/jobs?per_page=100"] = dict(total_count=1, jobs=[job])
            for bad in [dict(conclusion="failure"), dict(run_attempt=1), dict(name="other"), dict(head_sha="d"*40)]:
                with patch.dict(job, bad), self.assertRaises(ValueError):
                    repo.observe()
            self.assertFalse(repo.database.cycles())
            current = repo.observe()
            receipt = current["observation"].receipt
            self.assertIn("typst-build", receipt["modules"])
            self.assertEqual(receipt["local"]["typst-build"]["attempt"], 2)
            with patch.dict(receipt, local={}), self.assertRaises(ValueError):
                delivery.prepare(now=1100, **current)
            self.assertIsNone(delivery.prepare(now=1100, **current))

    def test_issue_free_merge_does_not_require_a_new_commission(self):
        from contextlib import nullcontext
        from types import SimpleNamespace

        with tempfile.TemporaryDirectory() as directory:
            repo = Consumer(Path(directory), "docs")
            manifest = {"path": "conductor/work-packages.json", "manifest_sha256": None}
            auth = {"packages": {"11": manifest}, "gates": list(rollout.GATES["propose"]),
                    "apps": {"writer": {"bot_id": 23, "installation_id": 77}}}
            session = SimpleNamespace(get=repo.get, config=repo.config, now=lambda: 1100, record=auth,
                                      verify=lambda: None, ledger=lambda n: nullcontext(repo.database))
            repo.routes["/repos/edithatogo/paper/pulls?state=open&per_page=100"] = []
            load = mc.load
            with patch.object(mc, "load", side_effect=lambda path: {"repositories": [repo.entry]}
                              if path == "registry/repositories.json" else load(path)):
                fake = Provider(delivery.observe(session, repo.rule))
                fake.remote = repo.remote
                saved = fake.publish()
                repo.record(fake.changes)
                repo.received(saved, fake.plan, retire=False)
                self.assertEqual(delivery.deliver(session, repo.rule)["state"], "retired")
                self.assertIsNone(delivery.deliver(session, repo.rule))
                repo.record({manifest["path"]: b"{}"})
                with self.assertRaises(ValueError):
                    delivery.observe(session, repo.rule)

    def test_green_descendant_cannot_replace_integration_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            repo = Consumer(Path(directory), "docs")
            repo.database.cycle = {"run_id": 44, "revision": "f"*40}
            writer = Provider(repo.observe())
            writer.remote = repo.remote
            saved = writer.publish()
            repo.record(writer.changes)
            repo.received(saved, writer.plan, retire=False)
            merge = repo.revision
            root = "/repos/edithatogo/paper"
            run = repo.routes[root + "/actions/runs/123"]
            integration = repo.routes[root + "/pulls/7"]
            repo.routes[root + "/actions/runs/122"] = run
            run["id"] = 122
            for job in repo.jobs["jobs"]:
                job["run_id"] = 122
            repo.routes[root + "/actions/runs/122/attempts/2/jobs?per_page=100"] = repo.jobs

            # An independently reviewed pin changes after integration and passes on its own.
            repo.config["producer"] = "d"*40
            repo.config["revisions"] = [{"commit": pin, "pins": dict.fromkeys(["docs-ci", "community"], pin)}
                                        for pin in ("a"*40, "d"*40)]
            repo.record(delivery.prepare(now=1100, **repo.observe()).files)
            repo.received(saved, writer.plan, retire=False)
            repo.routes[root + "/pulls/7"] = integration
            repo.routes[root + f"/compare/{merge}...{repo.revision}"] = {
                "status": "ahead", "merge_base_commit": {"sha": merge}}
            current = repo.observe()
            self.assertEqual(current["observation"].receipt["producer"], "d"*40)
            active, _ = repo.database.reservation()

            def retire():
                return delivery.retire(repo.database, active, repo.get, current)

            with patch.dict(run, conclusion="failure"), self.assertRaisesRegex(ValueError, "receiving_checks_failed"):
                retire()
            self.assertFalse(repo.database.cycles())
            self.assertEqual(retire()["state"], "retired")
            stamp, = repo.database.cycles()
            self.assertEqual(stamp["producer"], "a"*40)
            retirement = repo.database.store.read().events[-1]
            self.assertEqual(stamp["retirement_sha256"], mc.digest(retirement))
            self.assertNotEqual(stamp["retirement_sha256"], mc.digest(retirement["cycle"]))

    def test_docs(self):
        self.exercise("docs")

    def test_mixed(self):
        self.exercise("research")
