"""Public synthetic comparison; no model, network or downloaded tools in discovery."""

import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import ci_checker_comparison as v2
import local_ci_diagnosis as v1


SOURCE = 'a' * 40
OBSERVED = {'clean': (0, 0), 'unused': (1, 0), 'broken': (0, 1), 'both': (1, 1)}


class CheckerComparisonTests(unittest.TestCase):
    def run_case(self, *args, run=17, attempt=1, source=SOURCE, results=OBSERVED):
        with patch.object(v2, 'collect', return_value=results):
            return v2.comparison(run, attempt, source, 'unopened', *args)

    def setUp(self):
        self.packet = self.run_case()
        self.saved = {k: self.packet[k] for k in ('run_id', 'run_attempt', 'cohort_sha256', 'evidence_sha256')}
        self.saved.update(responses={}, resources={'baseline': {}, 'candidate': {}})

    def test_public_controls_preserve_the_collision_without_leaking_the_oracle(self):
        self.assertEqual(v1.digest(v2.CASES), 'e085dc33f0c6df674ece67f06352d2a5d52b1157428038873d25c2c886f11974')
        self.assertEqual(self.packet['disposition'], 'requests')
        self.assertFalse(self.packet['inference_authorized'])
        self.assertEqual(set(self.packet['requests']), {'d05', 'd06'})
        states, keys = [], set()
        for raw in self.packet['requests'].values():
            request = json.loads(raw)
            states.append(json.loads(request['state']))
            self.assertEqual({k.split('.')[0] for k in request['questions']}, {'class_v2', 'probe_v2'})
            self.assertFalse(keys.intersection(request['questions']))
            keys.update(request['questions'])
        self.assertEqual(states, [{'current': {'ruff_f401': 1, 'assertion': 1}, 'previous': None}] * 2)
        self.assertEqual(v2.route(None, (1, 1)), 'abstain')
        self.assertEqual(v2.route((0, 0), (1, 1)), 'abstain')
        self.assertEqual(v2.route((0, 0), (0, 0)), 'abstain')
        self.assertEqual(v2.route((1, 1), (1, 1)), 'abstain')

    def test_only_new_faults_are_credited_and_missing_is_not_abstention(self):
        report = self.run_case(self.saved)
        self.assertEqual(report['disposition'], 'comparison')
        self.assertEqual(report['baseline']['eligible'], 6)
        self.assertEqual(report['baseline']['correct_probes'], 4)
        self.assertEqual(report['baseline']['failure_class_accuracy_ppm'], 666666)
        self.assertEqual(report['baseline']['class_abstentions'], 2)
        self.assertEqual(report['candidate']['missing'], 2)
        self.assertEqual(report['candidate']['failure_class_accuracy_ppm'], 666666)
        self.assertEqual(report['baseline']['cases']['d03']['failure_class'], 'lint_violation')
        self.assertEqual(report['baseline']['cases']['d04']['failure_class'], 'test_regression')
        self.assertFalse(report['resources_complete'])
        self.assertFalse(report['promotion_authorized'])
        self.assertEqual(report['class_delta']['net_correct'], 0)
        self.assertEqual(report['class_delta']['conflicting_cases'], 2)

    def test_wrong_source_attempt_oracle_or_checker_inventory_blocks_the_batch(self):
        for kwargs in ({'run': 0}, {'attempt': True}, {'source': 'branch'}, {'results': {}},
                       {'results': dict(OBSERVED, extra=(0, 0))}):
            self.assertEqual(self.run_case(**kwargs)['disposition'], 'hold')
        for bad in (None, (True, 0), (1, 0.0), (1, 1), (2, 0), (1,), 'secret'):
            held = self.run_case(results=dict(OBSERVED, unused=bad))
            self.assertEqual(held['disposition'], 'hold')
            self.assertNotIn('secret', json.dumps(held))
            self.assertFalse(held.get('requests'))
        with patch.object(v2, 'CASES', v2.CASES + v2.CASES[:1]):
            self.assertEqual(self.run_case()['disposition'], 'hold')
        for exc in (FileNotFoundError('secret'), subprocess.TimeoutExpired('secret', 1)):
            with patch.object(v2, 'collect', side_effect=exc):
                held = v2.comparison(17, 1, SOURCE, 'unopened')
                self.assertEqual(held['disposition'], 'hold')
                self.assertNotIn('secret', json.dumps(held))

    def test_only_saved_bound_residuals_can_change_the_advice_arm(self):
        raw = self.packet['requests']['d06']
        req = json.loads(raw)
        answers = {}
        for name, question in req['questions'].items():
            choice = 'test_regression' if name.startswith('class_v2.') else 'tests'
            probs = dict.fromkeys(question['criteria'], 0)
            probs[choice] = 1
            answers[name] = dict(type='choice', choice=choice, probabilities=probs)
        reply = dict(model=req['model'], answers=answers, usage=dict(input_tokens=10, output_tokens=0))
        record = dict(request_sha256=hashlib.sha256(raw.encode()).hexdigest(), response=json.dumps(reply))
        self.saved['responses']['d06'] = record
        report = self.run_case(self.saved)
        self.assertEqual(report['class_delta']['net_correct'], 1)
        self.assertEqual(report['candidate']['correct_probes'], 5)
        self.assertFalse(report['model_executed'])
        for k in ('write', 'rerun', 'merge', 'inference', 'promotion'):
            self.assertFalse(report[k + '_authorized'])
        for edited in (dict(self.saved, responses={'d01': record}), dict(self.saved, responses={'d05': record}),
                       dict(self.saved, evidence_sha256='0' * 64), v1._synthetic_attempt('prompt'),
                       v1.comparison_requests(17, 1), None):
            self.assertEqual(self.run_case(edited)['disposition'], 'hold')
        self.assertEqual(v1.compare(self.saved, 17, 1)['disposition'], 'hold')
        for change in ({'run': 18}, {'attempt': 2}, {'source': 'b' * 40}):
            self.assertEqual(self.run_case(self.saved, **change)['disposition'], 'hold')
            self.assertNotEqual(self.run_case(**change)['requests']['d06'], raw)
        for name in answers:
            answers[name]['choice'] = 'transient'
        record['response'] = json.dumps(reply)
        report = self.run_case(self.saved)
        self.assertEqual(report['candidate']['invalid'], 1)
        self.assertEqual(report['candidate']['regressions_called_transient'], 1)
        self.assertEqual(report['class_delta']['net_correct'], 0)
        record['response'] = '{"model":1,"model":2}'
        self.assertEqual(self.run_case(self.saved)['disposition'], 'hold')

    def test_untrusted_context_or_substituted_archive_never_launches_checkers(self):
        env = dict(GITHUB_ACTIONS='true', GITHUB_REPOSITORY_ID='1318044577', RUNNER_ENVIRONMENT='github-hosted',
                   RUNNER_OS='Linux', RUNNER_ARCH='X64', GITHUB_RUN_ID='17', GITHUB_RUN_ATTEMPT='1',
                   CI_SOURCE_SHA=SOURCE)
        with tempfile.TemporaryDirectory() as temp:
            archive = Path(temp) / 'substitute'
            archive.write_bytes(b'not a Ruff toolchain')
            with patch.object(sys, 'argv', ['v2', '--requests', str(archive)]), \
                    patch.object(subprocess, 'check_output', return_value=SOURCE), \
                    patch.object(subprocess, 'run') as launch:
                for change in ({'RUNNER_ENVIRONMENT': 'self-hosted'}, {'GITHUB_REPOSITORY_ID': '1'},
                               {'CI_SOURCE_SHA': 'c' * 40}, {}):
                    with patch.dict(os.environ, dict(env, **change), clear=True), \
                            patch.object(sys, 'stdout', new_callable=io.StringIO) as out, \
                            patch.object(v2, 'collect', wraps=v2.collect) as collect:
                        self.assertEqual(v2.main(), 2)
                        self.assertEqual(json.loads(out.getvalue())['disposition'], 'hold')
                        self.assertEqual(collect.call_count, int(not change))
                launch.assert_not_called()

    def test_exit_codes_alone_are_not_observations(self):
        def result(code, out, err=b''):
            return subprocess.CompletedProcess([], code, out, err)

        lint, assertion = result(1, b'[{"code":"F401"}]'), result(1, b'assertion_failed\n')
        self.assertEqual(v2.outcome(lint, assertion), (1, 1))
        self.assertEqual(v2.outcome(result(0, b'[]'), result(0, b'passed\n')), (0, 0))
        for pair in ((result(2, b'[]'), assertion), (result(1, b'[]'), assertion),
                     (result(1, b'[{"code":"F402"}]'), assertion), (result(1, lint.stdout, b'!'), assertion),
                     (lint, result(1, b'')), (lint, result(1, assertion.stdout, b'Traceback')),
                     (lint, result(0, assertion.stdout)), (lint, result(-9, b''))):
            with self.assertRaises(ValueError):
                v2.outcome(*pair)
