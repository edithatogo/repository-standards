"""Host orchestration with simulated containers; not a containment attestation."""
import os
import signal
import sys
from pathlib import Path
from subprocess import TimeoutExpired
from tempfile import TemporaryDirectory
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
        for arg in ("--network=none", "--read-only", "--cap-drop=ALL", "--pull=never", "--user=65534:65534",
                    "--memory=4g", "--memory-swap=4g", "--cpus=2", "--no-healthcheck", "--ipc=none",
                    "--pids-limit=64", "--log-driver=none", "--security-opt=no-new-privileges"):
            self.assertIn(arg, argv)
        self.assertFalse(any(a.startswith(("--mount", "--volume", "-v", "--env")) for a in argv))
        with self.assertRaises(ValueError):
            hosted.sandbox("tag:latest", "f03-" + "a"*32)

    def test_isolation_cleanup_is_verified_even_after_timeout_or_interruption(self):
        identifier = "b" * 64
        for outcome in ("passed", "timed_out", "output_limit", "interrupted"):
            with (self.subTest(outcome=outcome), TemporaryDirectory() as directory,
                  patch("runtime_isolation_canary.native_command",
                        side_effect=[identifier.encode() + b"\n", identifier.encode(), b""]) as docker,
                  patch.object(hosted.runtime, "_process") as process, patch.object(hosted.subprocess, "run")):
                if outcome == "interrupted":
                    process.side_effect = ValueError("interrupted")
                    with self.assertRaisesRegex(ValueError, "interrupted"):
                        hosted.isolated(IMAGES["check"], b"{}", Path(directory), 2)
                else:
                    process.return_value = {"status": outcome}
                    self.assertEqual(hosted.isolated(IMAGES["check"], b"{}", Path(directory), 2),
                                     process.return_value)
                argv, _, _, seconds, _ = process.call_args.args
                self.assertEqual(argv, [hosted.DOCKER, "start", "--attach", "--interactive", identifier])
                self.assertTrue(0 < seconds <= 2)
                self.assertEqual(process.call_args.kwargs["environment"], hosted.ENV)
                create, remove, verify = [call.args[0] for call in docker.call_args_list]
                self.assertEqual(create[0], "create")
                self.assertEqual(remove, ["rm", "-f", identifier])
                self.assertEqual(verify, ["ps", "-aq", "--no-trunc", "--filter", "id=" + identifier])

    def test_cleanup_ambiguity_never_returns_a_successful_worker_result(self):
        identifier = b"a" * 64
        for replies in ([identifier, ValueError("remove failed")], [identifier, identifier, identifier],
                        [identifier, identifier, TimeoutExpired("ps", 10)]):
            with (self.subTest(replies=replies), TemporaryDirectory() as directory,
                  patch("runtime_isolation_canary.native_command", side_effect=replies),
                  patch.object(hosted.runtime, "_process", return_value={"status": "passed"}) as process,
                  patch.object(hosted.subprocess, "run"), self.assertRaises(ValueError)):
                hosted.isolated(IMAGES["check"], b"{}", Path(directory), 2)
            process.assert_called_once()

    def test_no_start_without_a_bounded_payload_budget_and_exact_identity(self):
        for payload, seconds in ((b"x" * (hosted.runtime.MAX_PROMPT_BYTES + 1), 1), (b"{}", 301),
                                 (b"{}", True), (b"{}", 0), ("untyped", 1)):
            with (self.subTest(seconds=seconds), TemporaryDirectory() as directory,
                  patch("runtime_isolation_canary.native_command") as docker, patch.object(hosted.subprocess, "run"),
                  patch.object(hosted.runtime, "_process") as process, self.assertRaises(ValueError)):
                hosted.isolated(IMAGES["check"], payload, Path(directory), seconds)
            docker.assert_not_called()
            process.assert_not_called()
        for identity in (b"bad", b"b" * 63, b"a" * 64 + b"\n" + b"b" * 64):
            with (TemporaryDirectory() as directory, patch.object(hosted.subprocess, "run"),
                  patch("runtime_isolation_canary.native_command", return_value=identity),
                  patch.object(hosted.runtime, "_process") as process, self.assertRaises(ValueError)):
                hosted.isolated(IMAGES["check"], b"{}", Path(directory), 2)
            process.assert_not_called()

    def test_creation_timeout_reconciles_only_the_owned_container_and_never_starts(self):
        identifier = b"a" * 64
        with (TemporaryDirectory() as directory, patch.object(hosted.runtime, "_process") as process,
              patch("runtime_isolation_canary.native_command",
                    side_effect=[TimeoutExpired("create", 1), identifier, identifier, b""]) as docker,
              self.assertRaisesRegex(ValueError, "container_creation_unverified")):
            hosted.isolated(IMAGES["check"], b"{}", Path(directory), 1)
        process.assert_not_called()
        create, lookup, remove, verify = [call.args[0] for call in docker.call_args_list]
        label = "f03.owner=" + create[create.index("--name") + 1]
        self.assertIn("--label=" + label, create)
        self.assertEqual(lookup, ["ps", "-aq", "--no-trunc", "--filter", "label=" + label])
        self.assertEqual(remove[-1], identifier.decode())
        self.assertEqual(verify[-1], "id=" + identifier.decode())

    def test_creation_spends_the_call_budget_without_resetting_it(self):
        identifier = b"a" * 64
        with (TemporaryDirectory() as directory, patch.object(hosted.runtime, "_process") as process,
              patch.object(hosted.time, "monotonic", side_effect=[0, 301]),
              patch("runtime_isolation_canary.native_command", side_effect=[identifier, identifier, b""]) as docker,
              self.assertRaisesRegex(ValueError, "worker_budget_exhausted")):
            hosted.isolated(IMAGES["check"], b"{}", Path(directory), 300)
        process.assert_not_called()
        self.assertEqual(docker.call_args_list[-1].args[0][-1], "id=" + identifier.decode())

    def test_container_controls_isolate_their_session_from_group_cancellation(self):
        # Replace only the Docker executable. A session leader cannot receive
        # a runner group signal while the controller is deferring cancellation.
        run = hosted.subprocess.run

        def probe(argv, **kwargs):
            self.assertEqual(argv[0], hosted.DOCKER)
            return run([sys.executable, "-I", "-S", "-c",
                        "import os; print(int(os.getpid() == os.getsid(0)))"], **kwargs)

        with patch.object(hosted.subprocess, "run", side_effect=probe):
            self.assertEqual(hosted._control(["ps"]).strip(), b"1")

    def test_cancellation_during_create_or_remove_still_confirms_absence(self):
        identifier = b"a" * 64
        for phase, sig in (("create", signal.SIGINT), ("rm", signal.SIGTERM)):
            previous = signal.getsignal(sig)

            def control(args, *, timeout):
                if args[0] == phase:
                    handler = signal.getsignal(sig)
                    self.assertIsNot(handler, previous)
                    handler(sig, None)
                return b"" if args[0] == "ps" else identifier

            with (self.subTest(phase=phase), TemporaryDirectory() as directory,
                  patch("runtime_isolation_canary.native_command", side_effect=control) as docker,
                  patch.object(hosted.runtime, "_process", return_value={"status": "passed"}) as process):
                with self.assertRaisesRegex(ValueError, "worker_interrupted"):
                    hosted.isolated(IMAGES["check"], b"{}", Path(directory), 2)
                self.assertIs(signal.getsignal(sig), previous)
                self.assertEqual(process.call_count, int(phase == "rm"))
                self.assertEqual([call.args[0][0] for call in docker.call_args_list], ["create", "rm", "ps"])

    def test_worker_cannot_pass_after_cleanup_exceeds_deadline(self):
        identifier = b"a" * 64
        with (TemporaryDirectory() as directory, patch.object(hosted.time, "monotonic", side_effect=[0, 0, 302]),
              patch.object(hosted.runtime, "_process", return_value={"status": "passed"}),
              patch("runtime_isolation_canary.native_command", side_effect=[identifier, identifier, b""]) as docker,
              self.assertRaisesRegex(ValueError, "worker_budget_exhausted")):
            hosted.isolated(IMAGES["check"], b"{}", Path(directory), 300)
        self.assertEqual(docker.call_args_list[-1].args[0][0], "ps")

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
