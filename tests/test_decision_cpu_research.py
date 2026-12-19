import hashlib
import json
import unittest
from pathlib import Path

from decision_native_batch import prepare_requests
from decision_cpu_probe import collect, version_definitions, MODEL_ALIAS
from decision_cpu_research import weight_url_allowed, copy_exact, ResearchError, IMAGE

FIXTURE = Path(__file__).parent / 'fixtures' / 'decision-maintenance-v1.json'


class CpuResearchTests(unittest.TestCase):
    def test_only_fixed_fixture_requests_no_retry(self):
        seen = []

        def post(body, timeout):
            seen.append(body)
            return 'response', json.dumps({'model': MODEL_ALIAS, 'answers': {'eligibility': {
                'type': 'choice', 'choice': 'eligible', 'probabilities': {'eligible': .8, 'ineligible': .2}}},
                'usage': {'input_tokens': 20, 'output_tokens': 0}}).encode()

        result = collect(FIXTURE, post, remaining=lambda: 100)
        plan = prepare_requests(FIXTURE)
        self.assertEqual(seen, [body for arm in plan.values() for body in arm.values()])
        self.assertEqual(result['attempted'], 32)
        self.assertEqual(result['valid_responses'], 32)
        self.assertTrue(result['complete'])
        self.assertFalse(result['write_authorized'])
        self.assertFalse(result['promotion_authorized'])

    def test_failed_calls_retained_without_retries(self):
        calls = []

        def post(body, timeout):
            calls.append(body)
            return 'unavailable', None

        result = collect(FIXTURE, post, remaining=lambda: 100)
        self.assertEqual(len(calls), 3)
        self.assertEqual(result['attempted'], 3)
        self.assertEqual(result['valid_responses'], 0)
        self.assertFalse(result['complete'])

    def test_expired_run_does_not_call(self):
        def post(*args):
            self.fail('call after deadline')
        result = collect(FIXTURE, post, remaining=lambda: 0)
        self.assertEqual(result['attempted'], 0)

    def test_version_definitions_do_not_include_version_needs(self):
        output = """Version definition section '.gnu.version_d' contains 2 entries:
  000000: Rev: 1 Flags: BASE Index: 1 Cnt: 1 Name: libc.so.6
  0x001c: Rev: 1 Flags: none Index: 2 Cnt: 1 Name: GLIBC_2.34
Version needs section '.gnu.version_r' contains 1 entry:
  0x0010: Name: GLIBC_9.99 Flags: none Version: 3
"""
        self.assertEqual(version_definitions(output), {'libc.so.6', 'GLIBC_2.34'})

    def test_weight_redirect_allowlist(self):
        weight_url_allowed('https://cas-bridge.xethub.hf.co/x?sig=y', initial=False)
        for url in ('http://cas-bridge.xethub.hf.co/x', 'https://evil.invalid/x',
                    'https://cas-bridge.xethub.hf.co.evil.invalid/x',
                    'https://user@cas-bridge.xethub.hf.co/x',
                    'https://cas-bridge.xethub.hf.co:444/x'):
            with self.subTest(url=url), self.assertRaises(ResearchError):
                weight_url_allowed(url, initial=False)
        self.assertIn('@sha256:', IMAGE)

    def test_copy_exact_size_and_digest(self):
        import io
        raw = b'fixture'
        for body, size, sha in ((raw, len(raw), '0' * 64),
                                (raw + b'x', len(raw), hashlib.sha256(raw).hexdigest()),
                                (raw[:-1], len(raw), hashlib.sha256(raw).hexdigest())):
            with self.assertRaises(ResearchError):
                copy_exact(io.BytesIO(body), io.BytesIO(), size, sha, lambda: 10)
        out = io.BytesIO()
        copy_exact(io.BytesIO(raw), out, len(raw), hashlib.sha256(raw).hexdigest(), lambda: 10)
        self.assertEqual(out.getvalue(), raw)


if __name__ == '__main__':
    unittest.main()
