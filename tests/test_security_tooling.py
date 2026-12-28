"""Inert input checks for pinned acquisition and strictly offline verification."""

from __future__ import annotations

import copy
import hashlib
import io
import json
from pathlib import Path
import signal
import tarfile
import tempfile
import time
import unittest
from unittest import mock
import zipfile

import security_tooling as tooling


PAYLOAD = b"inert executable identity fixture\n"


class Response(io.BytesIO):
    def geturl(self):
        return "https://release-assets.githubusercontent.com/fixture"


class ToolingTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="security-tooling-tests-")
        self.directory = Path(self.temporary.name)
        self.lock = copy.deepcopy(tooling.load_lock())
        self.platform = mock.patch.object(tooling.platform, "system", return_value="Linux")
        self.machine = mock.patch.object(tooling.platform, "machine", return_value="x86_64")
        self.platform.start()
        self.machine.start()
        self.addCleanup(self.platform.stop)
        self.addCleanup(self.machine.stop)
        self.addCleanup(self.temporary.cleanup)

    def bind(self, asset: bytes, kind="raw", member=None):
        record = self.lock["tools"]["zizmor"]
        record["asset"].update(sha256=hashlib.sha256(asset).hexdigest(), size=len(asset),
                               format=kind, member=member)
        record["executable"] = {"size": len(PAYLOAD), "sha256": hashlib.sha256(PAYLOAD).hexdigest()}
        return record

    def acquire(self, asset):
        opener = mock.Mock()
        opener.open.return_value = Response(asset)
        with mock.patch.object(tooling.urllib.request, "build_opener", return_value=opener):
            result = tooling.acquire_tool("zizmor", self.directory, self.lock)
        return result

    def test_missing_tool_never_acquires_during_verification(self):
        with mock.patch.object(tooling, "_download", side_effect=AssertionError("unexpected acquisition")):
            with self.assertRaisesRegex(tooling.ToolingError, "missing_or_unreadable"):
                tooling.verify_tool("zizmor", self.directory)

    def test_locked_raw_download_and_repeated_offline_verification(self):
        self.bind(PAYLOAD)
        binary = self.acquire(PAYLOAD)
        self.assertEqual(binary.read_bytes(), PAYLOAD)
        with mock.patch.object(tooling, "_download", side_effect=AssertionError("unexpected acquisition")):
            self.assertEqual(tooling.verify_tool("zizmor", self.directory, self.lock), binary)
            self.assertEqual(tooling.acquire_tool("zizmor", self.directory, self.lock), binary)
        self.assertEqual(sorted(p.name for p in self.directory.iterdir()), ["zizmor"])

    def test_asset_size_and_digest_mismatch_leave_no_executable(self):
        self.bind(PAYLOAD)
        for asset in (PAYLOAD[:-1], PAYLOAD + b"extra", b"X" * len(PAYLOAD)):
            with self.subTest(size=len(asset)):
                with self.assertRaises(tooling.ToolingError):
                    self.acquire(asset)
                self.assertFalse((self.directory / "zizmor").exists())
                self.assertEqual(list(self.directory.iterdir()), [])

    def test_corrupt_cached_tool_is_preserved_and_not_silently_refetched(self):
        self.bind(PAYLOAD)
        binary = self.acquire(PAYLOAD)
        binary.chmod(0o700)
        binary.write_bytes(b"X" * len(PAYLOAD))
        with mock.patch.object(tooling, "_download", side_effect=AssertionError("unexpected repair")):
            with self.assertRaisesRegex(tooling.ToolingError, "digest_mismatch"):
                tooling.acquire_tool("zizmor", self.directory, self.lock)
        self.assertEqual(binary.read_bytes(), b"X" * len(PAYLOAD))

    def test_archive_publishes_only_exact_regular_binary(self):
        for kind in ("tar.gz", "zip"):
            with self.subTest(kind=kind):
                buffer = io.BytesIO()
                if kind == "tar.gz":
                    with tarfile.open(fileobj=buffer, mode="w:gz") as archive:
                        for name, content in (("README", b"fixture"), ("zizmor", PAYLOAD)):
                            info = tarfile.TarInfo(name)
                            info.size = len(content)
                            archive.addfile(info, io.BytesIO(content))
                else:
                    with zipfile.ZipFile(buffer, mode="w") as archive:
                        archive.writestr("README", b"fixture")
                        archive.writestr("zizmor", PAYLOAD)
                asset = buffer.getvalue()
                self.bind(asset, kind, "zizmor")
                binary = self.acquire(asset)
                self.assertEqual(binary.read_bytes(), PAYLOAD)
                self.assertEqual(sorted(p.name for p in self.directory.iterdir()), ["zizmor"])
                binary.unlink()

    def test_missing_archive_member_and_wrong_binary_hash_fail(self):
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, mode="w") as archive:
            archive.writestr("README", b"fixture")
        asset = buffer.getvalue()
        self.bind(asset, "zip", "zizmor")
        with self.assertRaisesRegex(tooling.ToolingError, "invalid_executable_member"):
            self.acquire(asset)
        self.assertFalse((self.directory / "zizmor").exists())
        self.bind(PAYLOAD)
        self.lock["tools"]["zizmor"]["executable"]["sha256"] = "0" * 64
        with self.assertRaisesRegex(tooling.ToolingError, "invalid_raw_asset_binding"):
            self.acquire(PAYLOAD)

    def test_symlink_and_nonexecutable_inputs_are_not_verified(self):
        self.bind(PAYLOAD)
        original = self.directory / "original"
        original.write_bytes(PAYLOAD)
        original.chmod(0o500)
        binary = self.directory / "zizmor"
        binary.symlink_to(original)
        with self.assertRaisesRegex(tooling.ToolingError, "symlink"):
            tooling.verify_tool("zizmor", self.directory, self.lock)
        binary.unlink()
        binary.write_bytes(PAYLOAD)
        binary.chmod(0o400)
        with self.assertRaisesRegex(tooling.ToolingError, "not_executable"):
            tooling.verify_tool("zizmor", self.directory, self.lock)

    def test_non_linux_execution_and_source_directory_acquisition_are_rejected(self):
        with mock.patch.object(tooling.platform, "system", return_value="Windows"):
            with self.assertRaisesRegex(tooling.ToolingError, "unsupported_tool_platform"):
                tooling.verify_tool("zizmor", self.directory, self.lock)
        source = tooling.DEFAULT_LOCK.parents[1] / ".generated" / "security-tool-test-output"
        with self.assertRaisesRegex(tooling.ToolingError, "inside_source"):
            tooling.acquire_tool("zizmor", source, self.lock)
        self.assertFalse(source.exists())

    def test_floating_urls_and_duplicate_lock_keys_are_rejected(self):
        self.lock["tools"]["zizmor"]["asset"]["url"] = "https://github.com/zizmorcore/zizmor/releases/latest"
        with self.assertRaisesRegex(tooling.ToolingError, "invalid_tool_asset"):
            tooling.validate_lock(self.lock)
        lock_path = self.directory / "lock.json"
        lock_path.write_text('{"schema_version":1,"schema_version":1}')
        with self.assertRaisesRegex(tooling.ToolingError, "duplicate_lock_key"):
            tooling.load_lock(lock_path)

    def test_malformed_provenance_shapes_have_fixed_errors(self):
        for field in ("license", "release_url", "format"):
            for value in (["PRIVATE_SENTINEL"], {"private": "PRIVATE_SENTINEL"}, None):
                lock = copy.deepcopy(self.lock)
                record = lock["tools"]["zizmor"]
                target = record["asset"] if field == "format" else record
                target[field] = value
                with self.subTest(field=field, value=value):
                    with self.assertRaises(tooling.ToolingError) as raised:
                        tooling.validate_lock(lock)
                    self.assertNotIn("PRIVATE_SENTINEL", str(raised.exception))

    def test_deep_and_invalid_json_shapes_have_fixed_errors(self):
        lock_path = self.directory / "lock.json"
        for content in ('[]', '{"tools":["PRIVATE_SENTINEL"]}', "[" * 2000 + "0" + "]" * 2000):
            lock_path.write_text(content)
            with self.subTest(size=len(content)):
                with self.assertRaises(tooling.ToolingError) as raised:
                    tooling.load_lock(lock_path)
                self.assertNotIn("PRIVATE_SENTINEL", str(raised.exception))
        for error in (TypeError, RecursionError):
            with (self.subTest(error=error.__name__),
                  mock.patch.object(tooling.json, "loads", side_effect=error("PRIVATE_SENTINEL"))):
                with self.assertRaisesRegex(tooling.ToolingError, "unreadable_security_tool_lock"):
                    tooling.load_lock(lock_path)

    def test_download_deadline_interrupts_open_and_read_and_restores_signal(self):
        self.bind(PAYLOAD)
        original_handler = signal.getsignal(signal.SIGALRM)
        original_timer = signal.getitimer(signal.ITIMER_REAL)
        self.assertEqual(original_timer, (0.0, 0.0))
        for phase in ("open", "read"):
            completed_delay = []

            def delayed(*_args, **_kwargs):
                time.sleep(2)
                completed_delay.append(True)

            response = Response(PAYLOAD)
            opener = mock.Mock()
            if phase == "open":
                def open_response(*_args, **_kwargs):
                    delayed()
                    return response

                opener.open.side_effect = open_response
            else:
                opener.open.return_value = response
                response.read = mock.Mock(side_effect=delayed)
            with (self.subTest(phase=phase),
                  mock.patch.object(tooling, "DOWNLOAD_TIMEOUT_SECONDS", 0.05),
                  mock.patch.object(tooling.urllib.request, "build_opener", return_value=opener)):
                started = time.monotonic()
                with self.assertRaisesRegex(tooling.ToolingError, "asset_download_budget_exceeded"):
                    tooling.acquire_tool("zizmor", self.directory, self.lock)
                self.assertLess(time.monotonic() - started, 1)
                self.assertEqual(completed_delay, [])
                self.assertEqual(list(self.directory.iterdir()), [])
                self.assertIs(signal.getsignal(signal.SIGALRM), original_handler)
                self.assertEqual(signal.getitimer(signal.ITIMER_REAL), original_timer)
            response.close()

    def test_existing_realtime_timer_is_preserved_without_acquisition(self):
        self.bind(PAYLOAD)
        handler = signal.getsignal(signal.SIGALRM)
        original_timer = signal.getitimer(signal.ITIMER_REAL)
        self.assertEqual(original_timer, (0.0, 0.0))
        signal.setitimer(signal.ITIMER_REAL, 5)
        try:
            with mock.patch.object(tooling.urllib.request, "build_opener") as opener:
                with self.assertRaisesRegex(tooling.ToolingError, "download_timer_in_use"):
                    tooling.acquire_tool("zizmor", self.directory, self.lock)
                opener.assert_not_called()
            remaining, interval = signal.getitimer(signal.ITIMER_REAL)
            self.assertGreater(remaining, 0)
            self.assertLessEqual(remaining, 5)
            self.assertEqual(interval, 0)
            self.assertIs(signal.getsignal(signal.SIGALRM), handler)
        finally:
            signal.setitimer(signal.ITIMER_REAL, *original_timer)

    def test_malformed_cli_arguments_do_not_expose_supplied_values(self):
        valid = ["verify", "--tool", "zizmor", "--directory", str(self.directory)]
        for arguments in (
            ["PRIVATE_SENTINEL", *valid[1:]],
            ["verify", "--tool", "PRIVATE_SENTINEL", *valid[3:]],
            [*valid, "--PRIVATE_SENTINEL"],
        ):
            output = io.StringIO()
            with self.subTest(arguments=arguments), mock.patch("sys.stderr", output):
                self.assertEqual(tooling.main(arguments), 2)
            self.assertEqual(json.loads(output.getvalue()), {"tool": "security-tooling", "status": "error"})
            self.assertNotIn("PRIVATE_SENTINEL", output.getvalue())

    def test_cli_error_output_contains_no_supplied_path_or_exception(self):
        private_path = self.directory / "private-case-label"
        output = io.StringIO()
        with mock.patch("sys.stderr", output):
            code = tooling.main(["verify", "--tool", "zizmor", "--directory", str(private_path)])
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(output.getvalue()), {"tool": "security-tooling", "status": "error"})
        self.assertNotIn("private-case-label", output.getvalue())


if __name__ == "__main__":
    unittest.main()
