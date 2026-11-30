"""Local transport and key contracts, with no real data or model inference."""
import socket
from unittest.mock import Mock

import pytest
from security import dlp_socket, local_dlp


@pytest.mark.parametrize("key", [("ordinary",), object()])
def test_unsupported_dictionary_key_rejected(key):
    with pytest.raises(local_dlp.DLPUnavailable, match="Unsupported dictionary key"):
        local_dlp.sanitize_context({key: None})


def test_scalar_keys_preserved_and_redacted_collisions_rejected(monkeypatch):
    monkeypatch.setattr(local_dlp, "redact_sensitive_data", lambda value: "clean")
    assert local_dlp.sanitize_context({"ordinary": None, 1: False, None: 2}) == {
        "clean": None, 1: False, None: 2,
    }
    with pytest.raises(local_dlp.DLPUnavailable, match="Redacted-key collision"):
        local_dlp.sanitize_context({"first": None, "second": None})


def test_socket_setup_applies_finite_io_timeout():
    receiver, sender = socket.socketpair()
    with receiver, sender:
        handler = dlp_socket.DLPRequestHandler.__new__(dlp_socket.DLPRequestHandler)
        handler.request = receiver
        handler.setup()
        try:
            timeout = receiver.gettimeout()
            assert timeout is not None and 0 < timeout < 5
        finally:
            handler.finish()


def test_timeout_failure_is_value_free_and_write_timeout_is_handled():
    handler = dlp_socket.DLPRequestHandler.__new__(dlp_socket.DLPRequestHandler)
    handler.rfile = Mock()
    handler.rfile.readline.side_effect = TimeoutError("ordinary fixture")
    handler.wfile = Mock()
    handler.wfile.write.side_effect = TimeoutError("ordinary fixture")
    handler.handle()
    handler.wfile.write.assert_called_once_with(b'{"ok":false,"error":"DLP_REJECTED"}\n')
