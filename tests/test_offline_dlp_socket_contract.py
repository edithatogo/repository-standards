"""Standard-library broker checks; no model, real data or external service."""
from __future__ import annotations

import importlib
import importlib.util
import json
from pathlib import Path
import socket
import socketserver
import sys
import tempfile
import threading
import unittest
from unittest.mock import Mock, patch


SECURITY = Path(__file__).resolve().parents[1] / "security/offline-ai/security"
SPEC = importlib.util.spec_from_file_location(
    "_offline_dlp_socket_contract", SECURITY / "__init__.py",
    submodule_search_locations=[str(SECURITY)],
)
PACKAGE = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = PACKAGE
SPEC.loader.exec_module(PACKAGE)
BROKER = importlib.import_module(SPEC.name + ".dlp_socket")


@unittest.skipUnless(hasattr(socket, "AF_UNIX"), "Unix socket unavailable")
class OfflineDLPSocketContractTests(unittest.TestCase):
    def test_handler_setup_sets_finite_socket_io_timeout(self):
        receiver, sender = socket.socketpair()
        with receiver, sender:
            handler = BROKER.DLPRequestHandler.__new__(BROKER.DLPRequestHandler)
            handler.request = receiver
            handler.setup()
            try:
                timeout = receiver.gettimeout()
                self.assertIsNotNone(timeout)
                self.assertGreater(timeout, 0)
                self.assertLess(timeout, 5)
            finally:
                handler.finish()

    def test_read_timeout_returns_fixed_failure_without_model(self):
        handler = BROKER.DLPRequestHandler.__new__(BROKER.DLPRequestHandler)
        handler.rfile = Mock()
        handler.rfile.readline.side_effect = TimeoutError("ordinary fixture")
        handler.wfile = Mock()
        with patch.object(BROKER, "sanitize_context") as sanitize:
            handler.handle()
        sanitize.assert_not_called()
        handler.wfile.write.assert_called_once_with(b'{"ok":false,"error":"DLP_REJECTED"}\n')

    def test_write_timeout_is_handled(self):
        handler = BROKER.DLPRequestHandler.__new__(BROKER.DLPRequestHandler)
        handler.rfile = Mock()
        handler.rfile.readline.return_value = b'{"payload":42}\n'
        handler.wfile = Mock()
        handler.wfile.write.side_effect = TimeoutError("ordinary fixture")
        handler.handle()
        handler.wfile.write.assert_called_once_with(b'{"ok":true,"payload":42}\n')

    def test_bind_failure_preserves_original_error(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "dlp.sock"
            with patch.object(socketserver.UnixStreamServer, "server_bind",
                              side_effect=OSError("ordinary bind failure")):
                with self.assertRaisesRegex(OSError, "ordinary bind failure"):
                    BROKER.OfflineDLPServer(path)
            self.assertFalse(path.exists())

    def test_permission_failure_cleans_up_owned_socket(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "dlp.sock"
            with patch.object(BROKER.os, "chmod", side_effect=OSError("ordinary chmod failure")):
                with self.assertRaisesRegex(OSError, "ordinary chmod failure"):
                    BROKER.OfflineDLPServer(path)
            self.assertFalse(path.exists())

    def test_normal_local_round_trip_and_cleanup(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "dlp.sock"
            with BROKER.OfflineDLPServer(path) as server:
                self.assertEqual(path.stat().st_mode & 0o777, 0o600)
                thread = threading.Thread(target=server.serve_forever, daemon=True)
                thread.start()
                try:
                    for value in (42, True):
                        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
                            client.settimeout(4)
                            client.connect(str(path))
                            client.sendall(json.dumps({"payload": value}).encode() + b"\n")
                            with client.makefile("rb") as response:
                                self.assertEqual(json.loads(response.readline()),
                                                 {"ok": True, "payload": value})
                finally:
                    server.shutdown()
                    thread.join(timeout=4)
                    self.assertFalse(thread.is_alive())
            self.assertFalse(path.exists())


if __name__ == "__main__":
    unittest.main()
