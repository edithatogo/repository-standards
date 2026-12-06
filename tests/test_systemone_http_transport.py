"""Native local HTTP tests; no real provider or credential access."""
import hashlib
import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from decision_systemone import MAX_BYTES
from systemone_hosted_probe import probe_request
from systemone_http_transport import rehearse_loopback


def fixture_response(model='d1.3-ultra'):
    return json.dumps({'model': model, 'answers': {
        'dependency_change': {'type': 'noul', 'noul': 0.02},
        'change_class': {'type': 'choice', 'choice': 'documentation',
                         'probabilities': {'documentation': 0.96, 'dependency': 0.02, 'unknown': 0.02}},
        'impact': {'type': 'score', 'score': 0.2,
                   'legend': {'0': 'Local wording only', '1': 'Local behaviour change',
                              '2': 'Cross-repository behaviour change'},
                   'probabilities': {'0': 0.8, '1': 0.2, '2': 0}}},
        'usage': {'input_tokens': 512, 'output_tokens': 0}}).encode()


class TransportTests(unittest.TestCase):
    def server(self, *, status=200, body=None, headers=None, slow=False, chunked=False):
        body = fixture_response() if body is None else body
        headers = [('Content-Type', 'application/json'), ('Content-Length', str(len(body)))] if headers is None else headers
        requests = []
        release = threading.Event()

        class Handler(BaseHTTPRequestHandler):
            protocol_version = 'HTTP/1.1'

            def log_message(self, *_args):
                pass

            def do_POST(self):
                payload = self.rfile.read(int(self.headers['Content-Length']))
                requests.append((self.path, payload, self.headers.get('Authorization')))
                self.send_response(status)
                for name, value in headers:
                    self.send_header(name, value)
                self.send_header('Connection', 'close')
                self.end_headers()
                if slow:
                    release.wait(10)
                try:
                    if chunked:
                        self.wfile.write(f'{len(body):x}\r\n'.encode() + body + b'\r\n0\r\n\r\n')
                    else:
                        self.wfile.write(body)
                except OSError:
                    pass
                self.close_connection = True

        server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        server.daemon_threads = True
        thread = threading.Thread(target=server.serve_forever, kwargs={'poll_interval': 0.01}, daemon=True)
        thread.start()

        def cleanup():
            release.set()
            server.shutdown()
            server.server_close()
            thread.join(timeout=3)

        self.addCleanup(cleanup)
        return server.server_port, requests

    def assert_denied(self, result):
        for key in ('model_executed', 'provider_identity_verified', 'inference_authorized',
                    'admission_authorized', 'write_authorized', 'retry_authorized'):
            self.assertIs(result[key], False)
        self.assertIsNone(result['actual_billed_microusd'])
        self.assertNotIn('response', result)
        self.assertNotIn('answers', result)

    def test_exact_fixed_probe_and_normalized_usage_over_real_http(self):
        port, requests = self.server()
        result = rehearse_loopback(port)
        self.assertEqual(result['transport_status'], 'valid_fixture_response')
        self.assertEqual(result['http_status'], 200)
        self.assertEqual(result['reported_input_tokens'], 512)
        self.assertEqual(result['reported_output_tokens'], 0)
        self.assertTrue(result['expected_winners_match'])
        self.assertEqual(result['request_sha256'], hashlib.sha256(probe_request()).hexdigest())
        self.assertEqual(result['response_sha256'], hashlib.sha256(fixture_response()).hexdigest())
        self.assertEqual(requests, [('/decisions/v1/systemone', probe_request(), 'Bearer fixture-only')])
        self.assert_denied(result)

    def test_chunked_framing_is_bounded_and_supported(self):
        port, requests = self.server(headers=[('Content-Type', 'application/json; charset=utf-8'),
                                             ('Transfer-Encoding', 'chunked')], chunked=True)
        self.assertEqual(rehearse_loopback(port)['transport_status'], 'valid_fixture_response')
        self.assertEqual(len(requests), 1)

    def test_chunk_delimiters_and_terminal_line_are_strict(self):
        body = fixture_response()
        prefix = f'{len(body):x}\r\n'.encode() + body
        headers = [('Content-Type', 'application/json'), ('Transfer-Encoding', 'chunked')]
        for suffix in (b'XX0\r\n\r\n', b'\r\n0\r\n', b'\r\n0\r\nX-Trailer: value\r\n\r\n'):
            with self.subTest(suffix=suffix):
                port, requests = self.server(body=prefix + suffix, headers=headers)
                result = rehearse_loopback(port)
                self.assertEqual(result['transport_status'], 'invalid_response')
                self.assertEqual(len(requests), 1)
                self.assert_denied(result)

    def test_redirect_refused_without_second_request_or_location_disclosure(self):
        port, requests = self.server(status=307, body=b'raw private error',
                                     headers=[('Location', 'http://127.0.0.1:1/private'), ('Content-Length', '17')])
        result = rehearse_loopback(port)
        self.assertEqual(result['transport_status'], 'redirect_refused')
        self.assertEqual(len(requests), 1)
        self.assertNotIn('private', json.dumps(result))
        self.assert_denied(result)

    def test_provider_style_errors_have_no_retry_or_raw_body(self):
        for status, expected in ((401, 'refused'), (429, 'unavailable'), (503, 'unavailable')):
            with self.subTest(status=status):
                port, requests = self.server(status=status, body=b'raw private error')
                result = rehearse_loopback(port)
                self.assertEqual(result['transport_status'], expected)
                self.assertEqual(result['http_status'], status)
                self.assertEqual(len(requests), 1)
                self.assertNotIn('private', json.dumps(result))
                self.assert_denied(result)

    def test_bad_framing_is_rejected(self):
        body = fixture_response()
        good = [('Content-Type', 'application/json')]
        for headers in (good + [('Content-Length', str(len(body) + 1))],
                        good + [('Content-Length', str(len(body))), ('Content-Length', str(len(body)))],
                        good + [('Content-Length', str(MAX_BYTES + 1))],
                        good + [('Content-Length', str(len(body))), ('Transfer-Encoding', 'chunked')],
                        good + [('Content-Length', str(len(body))), ('Content-Encoding', 'gzip')],
                        [('Content-Type', 'text/html'), ('Content-Length', str(len(body)))],
                        good):
            with self.subTest(headers=headers):
                port, requests = self.server(body=body, headers=headers)
                result = rehearse_loopback(port)
                self.assertEqual(result['transport_status'], 'invalid_response')
                self.assertEqual(len(requests), 1)
                self.assert_denied(result)

    def test_oversize_chunked_body_and_wrong_model_are_held(self):
        port, requests = self.server(body=b'x' * (MAX_BYTES + 1),
                                     headers=[('Content-Type', 'application/json'), ('Transfer-Encoding', 'chunked')],
                                     chunked=True)
        self.assertEqual(rehearse_loopback(port)['transport_status'], 'invalid_response')
        self.assertEqual(len(requests), 1)
        port, requests = self.server(body=fixture_response('d1.2'))
        result = rehearse_loopback(port)
        self.assertEqual(result['transport_status'], 'invalid_response')
        self.assertEqual(len(requests), 1)
        self.assert_denied(result)

    def test_silent_body_obeys_outer_deadline_and_never_retries(self):
        port, requests = self.server(slow=True)
        result = rehearse_loopback(port, timeout=2)
        self.assertEqual(result['transport_status'], 'timeout_unknown')
        self.assertEqual(len(requests), 1)
        self.assert_denied(result)

    def test_invalid_port_and_budget_never_connect(self):
        port, requests = self.server()
        for invalid in (True, 0, 65536, '127.0.0.1'):
            self.assertEqual(rehearse_loopback(invalid)['transport_status'], 'invalid_context')
        for timeout in (True, 0, 11, float('nan')):
            self.assertEqual(rehearse_loopback(port, timeout=timeout)['transport_status'], 'invalid_context')
        self.assertEqual(requests, [])


if __name__ == '__main__':
    unittest.main()
