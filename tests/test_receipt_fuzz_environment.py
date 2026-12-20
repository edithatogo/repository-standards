"""Bind receipt-fuzz observations to the builder selected by the source."""

import contextlib
import hashlib
import importlib.util
import io
import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "receipt_fuzz_environment", ROOT / "tests/fuzz/record_environment.py"
)
environment = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(environment)
SELECTED = "gcr.io/oss-fuzz-base/base-builder-python@sha256:" + "a" * 64
OLD = "gcr.io/oss-fuzz-base/base-builder-python@sha256:" + "b" * 64


class ReceiptFuzzEnvironmentTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.source = self.root / "source"
        self.directory = self.source / ".clusterfuzzlite"
        self.directory.mkdir(parents=True)
        self.dockerfile = self.directory / "Dockerfile"
        self.dockerfile.write_text(f"# Synthetic selected source.\nFROM {SELECTED}\n")
        self.output = self.root / "observation.json"
        self.calls = []

    def docker(self, *, missing=False, mismatched=False, malformed=False):
        def command(arguments):
            self.calls.append(arguments)
            if arguments[:3] == ["docker", "image", "inspect"]:
                reference = arguments[3]
                if reference == SELECTED and missing:
                    return subprocess.CompletedProcess(arguments, 1, "", "")
                digest = OLD if reference == SELECTED and mismatched else reference
                return subprocess.CompletedProcess(arguments, 0, json.dumps([{
                    "Id": "sha256:" + "c" * 64,
                    "RepoDigests": digest if reference == SELECTED and malformed else [digest],
                    "RepoTags": [],
                }]), "")
            if arguments[:3] == ["docker", "image", "ls"]:
                # The old image is locally present; it must not replace the
                # Dockerfile's independently selected required digest.
                return subprocess.CompletedProcess(arguments, 0, OLD + "\n", "")
            if arguments[0] == "git":
                return subprocess.CompletedProcess(arguments, 0, "d" * 40 + "\n", "")
            raise AssertionError("Unexpected subprocess command")
        return command

    def observe(self, phase="before", **changes):
        with patch.object(environment, "command", self.docker(**changes)):
            with contextlib.redirect_stdout(io.StringIO()):
                result = environment.main([
                    "--source", str(self.source), "--phase", phase,
                    "--output", str(self.output),
                ])
        return result, json.loads(self.output.read_text())

    def test_print_builder_reads_source_without_running_commands(self):
        for reference in (SELECTED, OLD):
            with self.subTest(reference=reference):
                self.dockerfile.write_text(f"FROM {reference}\n")
                output = io.StringIO()
                with patch.object(environment, "command") as command:
                    with contextlib.redirect_stdout(output):
                        result = environment.main([
                            "--source", str(self.source), "--print-builder",
                        ])
                self.assertEqual(result, 0)
                self.assertEqual(output.getvalue(), reference + "\n")
                command.assert_not_called()

    def test_literal_lf_crlf_and_current_dockerfile_are_supported(self):
        for ending in ("\n", "\r\n"):
            with self.subTest(ending=repr(ending)):
                raw = ending.join([
                    " \t# Synthetic source: café.", " \t", f" \tFROM {SELECTED} \t",
                    "RUN printf café", "",
                ]).encode()
                self.dockerfile.write_bytes(raw)
                result = environment.builder_source(self.source)
                self.assertEqual(result["reference"], SELECTED)
                self.assertEqual(result["sha256"], hashlib.sha256(raw).hexdigest())
        current = (ROOT / ".clusterfuzzlite/Dockerfile").read_bytes()
        literal = [line[5:] for line in current.split(b"\n") if line.startswith(b"FROM ")]
        self.assertEqual(len(literal), 1)
        result = environment.builder_source(ROOT)
        self.assertEqual(result["reference"], literal[0].decode("ascii"))
        self.assertEqual(result["sha256"], hashlib.sha256(current).hexdigest())

    def test_nonliteral_lines_and_unicode_whitespace_are_rejected(self):
        for separator in ("\v", "\f", "\x85", "\u2028", "\u2029", "\xa0", "\r",
                          "\x1c", "\x1d", "\x1e"):
            for prefix in (separator, " \t" + separator):
                with self.subTest(prefix=repr(prefix)):
                    self.dockerfile.write_bytes(
                        (prefix + f"FROM {SELECTED}\nRUN true\n").encode()
                    )
                    with patch.object(environment, "command") as command:
                        with contextlib.redirect_stderr(io.StringIO()):
                            with contextlib.redirect_stdout(io.StringIO()):
                                result = environment.main([
                                    "--source", str(self.source), "--print-builder",
                                ])
                    self.assertEqual(result, 2)
                    command.assert_not_called()

    def test_hidden_second_stages_and_continued_instructions_are_rejected(self):
        hidden_stages = (
            f"FRO\\\nM {OLD}",
            f"FROM\\\n {OLD}",
            f"FRO\\ \t\nM {OLD}",
            f"F\\\nRO\\\nM {OLD}",
            f"FRO\\\n# A comment inside the continuation.\nM {OLD}",
            f"FROM\v{OLD}",
            f"FROM\f{OLD}",
            f"\vFROM {OLD}",
            f"\fFROM {OLD}",
            f"\x85FROM {OLD}",
            f"\u2028FROM {OLD}",
            f"\u2029FROM {OLD}",
            f"\xa0FROM {OLD}",
            f" \t\xa0from {OLD}",
        )
        contents = [f"FROM {SELECTED}\n{stage}\n" for stage in hidden_stages]
        contents.extend((
            f"FROM\\\n {SELECTED}\n",
            f"FROM {SELECTED}\nRUN true\\\n && true\n",
        ))
        for ending in ("\n", "\r\n"):
            for content in contents:
                with self.subTest(ending=repr(ending), content=repr(content)):
                    self.dockerfile.write_bytes(content.replace("\n", ending).encode())
                    with patch.object(environment, "command") as command:
                        with contextlib.redirect_stderr(io.StringIO()):
                            with contextlib.redirect_stdout(io.StringIO()):
                                result = environment.main([
                                    "--source", str(self.source), "--print-builder",
                                ])
                    self.assertEqual(result, 2)
                    command.assert_not_called()

    def test_nonliteral_comment_directive_boundaries_are_rejected(self):
        for name, value in (("syntax", "example.invalid/frontend"), ("escape", "`")):
            directives = [f"#{space}{name}={value}" for space in (
                "\v", "\f", "\x85", "\xa0", "\u2028", "\u2029", "\u3000",
            )]
            directives.append(f"# {name}\f={value}")
            for directive in directives:
                with self.subTest(directive=repr(directive)):
                    self.dockerfile.write_text(directive + f"\nFROM {SELECTED}\n")
                    with patch.object(environment, "command") as command:
                        with contextlib.redirect_stderr(io.StringIO()):
                            with contextlib.redirect_stdout(io.StringIO()):
                                result = environment.main([
                                    "--source", str(self.source), "--print-builder",
                                ])
                    self.assertEqual(result, 2)
                    command.assert_not_called()

    def test_before_and_after_bind_the_selected_source_bytes(self):
        for phase in ("before", "after"):
            with self.subTest(phase=phase):
                result, record = self.observe(phase)
                self.assertEqual(result, 0)
                self.assertTrue(record["required_image_identities_observed"])
                self.assertEqual(record["images"][0]["requested"], SELECTED)
                self.assertEqual(record["builder_source"], {
                    "path": ".clusterfuzzlite/Dockerfile",
                    "reference": SELECTED,
                    "sha256": hashlib.sha256(self.dockerfile.read_bytes()).hexdigest(),
                })
                self.assertFalse(record["executed_container_identity_attested"])
                self.assertTrue(record["transitive_action_images_use_mutable_tags"])

    def test_old_local_image_cannot_replace_missing_selected_builder(self):
        result, record = self.observe(missing=True)
        self.assertEqual(result, 2)
        self.assertFalse(record["required_image_identities_observed"])
        self.assertEqual(record["images"][0]["requested"], SELECTED)
        self.assertEqual(record["images"][0]["status"], "unavailable")
        self.assertEqual(record["other_oss_fuzz_images"][0]["repo_digests"], [OLD])

    def test_successful_inspection_with_wrong_digest_is_not_verified(self):
        for changes in ({"mismatched": True}, {"malformed": True}):
            with self.subTest(changes=changes):
                result, record = self.observe(**changes)
                self.assertEqual(result, 2)
                self.assertFalse(record["required_image_identities_observed"])
                self.assertEqual(record["images"][0]["status"], "mismatched")
                expected = [OLD] if "mismatched" in changes else SELECTED
                self.assertEqual(record["images"][0]["repo_digests"], expected)

    def test_post_run_removal_remains_explicit_without_invalidating_execution(self):
        result, record = self.observe("after", missing=True)
        self.assertEqual(result, 0)
        self.assertFalse(record["required_image_identities_observed"])
        self.assertEqual(record["images"][0]["status"], "unavailable")

    def test_unsupported_builder_declarations_fail_before_commands(self):
        for contents in (
            "FROM gcr.io/oss-fuzz-base/base-builder-python:latest\n",
            "FROM https://example.invalid/image@sha256:" + "a" * 64 + "\n",
            "ARG BUILDER\nFROM $BUILDER\n",
            f"# syntax=example.invalid/frontend\nFROM {SELECTED}\n",
            f"# escape=`\nFROM {SELECTED}\n",
            f"FROM {SELECTED}\nFROM {OLD}\n",
            f"FROM {SELECTED} AS builder\n",
            "FROM gcr.io/oss-fuzz-base/base-builder-python@sha256:short\n",
            "# No builder declaration.\n",
            "FROM " + SELECTED + "\\\n",
        ):
            with self.subTest(contents=contents):
                self.dockerfile.write_text(contents)
                with patch.object(environment, "command") as command:
                    with contextlib.redirect_stderr(io.StringIO()):
                        result = environment.main([
                            "--source", str(self.source), "--print-builder",
                        ])
                self.assertEqual(result, 2)
                command.assert_not_called()

    def test_nonregular_or_unbounded_source_is_rejected(self):
        external = self.root / "external"
        external.write_text(f"FROM {SELECTED}\n")
        self.dockerfile.unlink()
        self.dockerfile.symlink_to(external)
        with self.assertRaises(ValueError):
            environment.builder_source(self.source)
        self.dockerfile.unlink()
        self.dockerfile.write_bytes(b"#" * (64 * 1024 + 1))
        with self.assertRaises(ValueError):
            environment.builder_source(self.source)
        self.dockerfile.unlink()
        self.directory.rmdir()
        external_directory = self.root / "external-directory"
        external_directory.mkdir()
        (external_directory / "Dockerfile").write_text(f"FROM {SELECTED}\n")
        self.directory.symlink_to(external_directory, target_is_directory=True)
        with self.assertRaises(ValueError):
            environment.builder_source(self.source)

    def test_workflow_uses_canonical_reference_without_a_second_builder_pin(self):
        workflow = (ROOT / ".github/workflows/receipt-boundary-fuzz.yml").read_text()
        self.assertIn("--source _receipt-source --print-builder", workflow)
        self.assertIn('docker pull "$builder"', workflow)
        self.assertNotIn("base-builder-python@sha256:", workflow)
        step = workflow.split(
            "      - name: Pull official images and record local image identities\n", 1
        )[1].split("      - name:", 1)[0]
        script = textwrap.dedent(step.split("        run: |\n", 1)[1])
        checkout = self.root / "_receipt-source"
        shutil.copytree(self.source, checkout)
        recorder = checkout / "tests/fuzz/record_environment.py"
        recorder.parent.mkdir(parents=True)
        shutil.copyfile(ROOT / "tests/fuzz/record_environment.py", recorder)
        binaries = self.root / "bin"
        binaries.mkdir()
        # Launch the exact interpreter so copied virtualenvs retain their prefix.
        launcher = binaries / "python3"
        launcher.write_text('#!/bin/sh\nexec ' + shlex.quote(sys.executable) + ' "$@"\n')
        launcher.chmod(0o755)
        docker = binaries / "docker"
        docker.write_text(f"#!{sys.executable}\n" + textwrap.dedent('''\
            import json, os, sys
            args = sys.argv[1:]
            with open(os.environ["FUZZ_TEST_DOCKER_LOG"], "a") as log:
                log.write(json.dumps(args) + "\\n")
            if args[:2] == ["image", "inspect"]:
                print(json.dumps([{"Id": "sha256:" + "c" * 64,
                                   "RepoDigests": [args[2]]}]))
            elif args[0] == "pull" or args[:2] == ["image", "ls"]:
                pass
            else:
                raise SystemExit(3)
        '''))
        docker.chmod(0o755)
        git = binaries / "git"
        git.write_text("#!/bin/sh\nprintf '%s\\n' '" + "d" * 40 + "'\n")
        git.chmod(0o755)
        log = self.root / "docker-calls.jsonl"
        env = {**os.environ, "PATH": str(binaries) + os.pathsep + os.environ["PATH"],
               "FUZZ_TEST_DOCKER_LOG": str(log)}
        result = subprocess.run(
            ["bash", "--noprofile", "--norc", "-e", "-o", "pipefail", "-c", script],
            cwd=self.root, env=env, capture_output=True, text=True, timeout=10,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        calls = [json.loads(line) for line in log.read_text().splitlines()]
        self.assertEqual(calls[0], ["pull", SELECTED])
        self.assertIn(["image", "inspect", SELECTED], calls)
        record = json.loads((self.root / "fuzz-evidence/images-before.json").read_text())
        self.assertEqual(record["builder_source"]["reference"], SELECTED)
        log.unlink()
        for invalid_source in (
            "FROM unpinned:latest\n",
            f"FROM {SELECTED}\nFRO\\\nM {OLD}\n",
            f"FROM {SELECTED}\nFROM\v{OLD}\n",
        ):
            with self.subTest(invalid_source=repr(invalid_source)):
                (checkout / ".clusterfuzzlite/Dockerfile").write_text(invalid_source)
                rejected = subprocess.run(
                    ["bash", "--noprofile", "--norc", "-e", "-o", "pipefail", "-c", script],
                    cwd=self.root, env=env, capture_output=True, text=True, timeout=10,
                )
                self.assertNotEqual(rejected.returncode, 0)
                self.assertFalse(log.exists(), "Invalid source must stop before any Docker call")


if __name__ == "__main__":
    unittest.main()
