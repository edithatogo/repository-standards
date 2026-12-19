"""Host orchestration with simulated containers; not a containment attestation."""
import os
from unittest import TestCase
from unittest.mock import patch

import conductor_hosted as hosted
import test_issue_lifecycle_cycle as fixtures

IMAGES = {k: "example.invalid/f03@sha256:" + str(i)*64 for i, k in enumerate(("coding", "review", "check"), 1)}


class Sandbox:
    def __init__(self):
        self.roles = []
        self.attack = False

    def __call__(self, image, payload, output, seconds):
        value = hosted.mc.strict_json_loads(payload)
        role = value["role"]
        self.roles.append(role)
        assert seconds <= 300 and not any(".git" in p.split("/") for p in value["files"])
        assert str(output.parent).encode() not in payload
        if role == "check":
            assert image == IMAGES["check"] and value["files"]["value.txt"]["text"] == "good\n"
            raw = b"ok"
        else:
            packet = value["packet"]
            assert image == IMAGES["review" if role == "review" else "coding"]
            result = {"role": role, "base_sha": packet["base_sha"], "head_sha": packet["head_sha"],
                      "status": "complete", "summary": "fixture", "findings": [], "evidence": ["fixture"]}
            raw = hosted.mc.canonical({"result": result, "replacements":
                                       {} if role == "review" and not self.attack else {"value.txt": "good\n"}})
        path = output / "process.log"
        hosted.runtime._write(path, raw)
        return dict(output_path=str(path), output_sha256=hosted.mc.digest(raw), status="passed",
                    returncode=0, timed_out=False, output_limited=False)


def setup(test):
    # Never inherit developer hooks, filters or a daemon socket in the
    # fixture's Git database. Hosted checkout also starts with no user config.
    test.enterContext(patch.dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1"))
    fixture = fixtures.IssueLifecycleCycleTests()
    fixture.setUp()
    test.addCleanup(fixture.doCleanups)
    native = fixture.native
    native.config["runtime"] = hosted.cycle.HOSTED_RUNTIME
    native.config["limits"]["max_repair_rounds"] = 1
    native.save_config()
    native.checkpoint()
    fixture.prepare()
    fixture.adapter = hosted.HostedAdapter(native.config, IMAGES, attest=lambda digest: ("a"*64, hosted.GATES))
    return fixture


class HostedTests(TestCase):
    def test_isolation_contract(self):
        argv = hosted.sandbox(IMAGES["review"], "f03-" + "a"*32)
        for arg in ("--network=none", "--read-only", "--cap-drop=ALL", "--pull=never", "--user=65534:65534"):
            self.assertIn(arg, argv)
        self.assertFalse(any(a.startswith(("--mount", "--volume", "-v", "--env")) for a in argv))
        with self.assertRaises(ValueError):
            hosted.sandbox("tag:latest", "f03-" + "a"*32)

    def test_no_local_fallback_or_unqualified_dispatch(self):
        f = setup(self)
        with patch("conductor_hosted.isolated") as run:
            self.assertEqual(f.execute(f.adapter)["outcome"], "held")
            f.adapter.attest = lambda digest: ("a"*64, hosted.GATES - {"containment_tested"})
            self.assertEqual(f.execute(f.adapter, record=f.current(), check_runner=f.adapter.check)["outcome"], "held")
            run.assert_not_called()

    def test_real_cycle_with_synthetic_sandboxes(self):
        f = setup(self)
        worker = Sandbox()
        with patch("conductor_hosted.isolated", worker):
            result = f.execute(f.adapter, check_runner=f.adapter.check)
        self.assertEqual(result["outcome"], "candidate", result["reason"])
        self.assertEqual(worker.roles, ["implement", "check", "check", "review"])
        self.assertEqual(f.reconcile()["outcome"], "held")  # no isolated verifier

    def test_writing_review_and_untrusted_path_held(self):
        f = setup(self)
        worker = Sandbox()
        worker.attack = True
        with patch("conductor_hosted.isolated", worker):
            self.assertEqual(f.execute(f.adapter, check_runner=f.adapter.check)["outcome"], "held")
        self.assertEqual(f.current()["attempts"], 1)
        for path in ("AGENTS.md", "conductor/tracks/demo/plan.md", ".git/config", "../escape", "check.py"):
            with self.assertRaises(ValueError):
                hosted.replacements(f.root, hosted.sources(f.root), ["value.txt"], {path: "no"})
