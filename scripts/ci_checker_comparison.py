"""V2 checker experiment. Only fixed public fixtures run; no model or historical inputs."""

import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile

from _github_api import strict_json_loads
from decision_systemone import build_request
import local_ci_diagnosis as ci
from maintenance_ci_recovery import valid_id, valid_sha
from model_candidate_review import digest


# One incident family. The oracle names the newly injected fault. For d05/d06
# the evaluator knows the prior variant (broken/unused); neither arm observes it.
# ID, observed prior variant or None, current variant, class, probe.
CASES = (
    ('d01', 'clean', 'unused', 'lint_violation', 'lint'),
    ('d02', 'clean', 'broken', 'test_regression', 'tests'),
    ('d03', 'broken', 'both', 'lint_violation', 'lint'),
    ('d04', 'unused', 'both', 'test_regression', 'tests'),
    ('d05', None, 'both', 'lint_violation', 'lint'),
    ('d06', None, 'both', 'test_regression', 'tests'),
)
COHORT = 'e085dc33f0c6df674ece67f06352d2a5d52b1157428038873d25c2c886f11974'
# Ruff 0.14.10, x86_64 Linux, as in python-quality.yml. No runtime download.
RUFF_ARCHIVE = '4695e6375b1fa2b9c5f839218d695d8e701cfccb15d3f622b6a6feedb086bffb'
VARIANTS = {'clean': (0, 0), 'unused': (1, 0), 'broken': (0, 1), 'both': (1, 1)}
CHECK = """from toy import plus_one
if plus_one(2) != 3:
    print('assertion_failed')
    raise SystemExit(1)
print('passed')
"""
EXPORT = object()


def outcome(lint, assertion):
    """Reject tool errors, partial diagnostics and exit status without the matching observation."""
    diagnostics = strict_json_loads(lint.stdout, max_bytes=8192)
    if (lint.stderr or assertion.stderr or type(diagnostics) is not list
            or any(type(row) is not dict for row in diagnostics)
            or (lint.returncode, [row.get('code') for row in diagnostics]) not in ((0, []), (1, ['F401']))
            or (assertion.returncode, assertion.stdout) not in ((0, b'passed\n'), (1, b'assertion_failed\n'))):
        raise ValueError('checker_failure')
    return lint.returncode, assertion.returncode


def collect(archive):
    """Run a fixed pair of checks on each distinct synthetic snapshot, once per invocation."""
    if sys.implementation.name != 'cpython' or sys.version_info[:3] != (3, 15, 3):
        raise ValueError('checker_runtime')
    with Path(archive).open('rb') as f:
        raw = f.read(32 * 1024 * 1024 + 1)
    if hashlib.sha256(raw).hexdigest() != RUFF_ARCHIVE:
        raise ValueError('archive_identity')
    results = {}
    with tempfile.TemporaryDirectory() as private:
        ruff = Path(private) / 'ruff'
        with tarfile.open(fileobj=io.BytesIO(raw), mode='r:gz') as bundle:
            with bundle.extractfile('ruff-x86_64-unknown-linux-gnu/ruff') as executable:
                ruff.write_bytes(executable.read())
        ruff.chmod(0o500)
        for key, (unused, broken) in VARIANTS.items():
            cwd = Path(private) / key
            cwd.mkdir()
            src = 'import os\n' * unused + f'def plus_one(n):\n    return n + {1 + broken}\n'
            (cwd / 'toy.py').write_text(src, encoding='ascii')
            (cwd / 'check.py').write_text(CHECK, encoding='ascii')
            opts = dict(cwd=cwd, env={}, timeout=5, stdin=subprocess.DEVNULL, capture_output=True)
            lint = subprocess.run([ruff, 'check', '--isolated', '--no-cache', '--select', 'F401',
                                   '--output-format', 'json', 'toy.py'], **opts)
            assertion = subprocess.run([sys.executable, '-E', '-S', '-B', 'check.py'], **opts)
            results[key] = outcome(lint, assertion)
    return results


def route(previous, current):
    """Only a single newly failing checker resolves this controlled injection."""
    if previous is None:
        return 'abstain'
    new = [probe for probe, before, now in zip(('lint', 'tests'), previous, current, strict=True)
           if before == 0 and now == 1]
    return new[0] if len(new) == 1 else 'abstain'


def _state(previous, current):
    def view(pair):
        return None if pair is None else dict(ruff_f401=pair[0], assertion=pair[1])

    return json.dumps({'previous': view(previous), 'current': view(current)}, separators=(',', ':'))


def _request(state, evidence, key):
    questions = {
        'class_v2': {'type': 'choice', 'criteria': ci.CLASSES,
                     'instructions': 'Identify the newly introduced fault. 1 means failed; 0 passed. '
                                     'Null means no prior observation. Abstain without evidence.'},
        'probe_v2': {'type': 'choice',
                     'criteria': {k: ci.QUESTION['probe']['criteria'][k] for k in ('lint', 'tests', 'abstain')},
                     'instructions': 'Select one investigation for the new fault, or abstain if ambiguous.'},
    }
    template = build_request(state, questions, model='d1:3b')
    binding = digest(['ci_diagnosis', evidence, key, template.decode('ascii')])
    bound = {name + '.' + binding: question for name, question in questions.items()}
    return build_request(state, bound, model='d1:3b').decode('ascii')


def comparison(run, attempt, source, archive, saved=EXPORT):
    """Recollect for scoring. Never accept caller-supplied results, cases, code or commands."""
    hold = ci._report('hold', scope='synthetic', reason='checker_evidence')
    if (not valid_id(run) or not valid_id(attempt) or not valid_sha(source)
            or digest(CASES) != COHORT):
        return hold
    try:
        observed = collect(archive)
        python = hashlib.sha256(Path(sys.executable).read_bytes()).hexdigest()
    except (OSError, ValueError, subprocess.TimeoutExpired, tarfile.TarError):
        return hold
    if (observed != VARIANTS or any(type(v) is not int for pair in observed.values() for v in pair)):
        return hold
    evidence = digest(['ci-checkers-v2', COHORT, run, attempt, source, RUFF_ARCHIVE, python, observed])
    packet = ci._report('requests', scope='synthetic', run_id=run, run_attempt=attempt,
                        cohort_sha256=COHORT, evidence_sha256=evidence, requests={})
    rules, labels, unresolved = {}, [], {}
    for key, prior, head, truth, target in CASES:
        previous, current = observed.get(prior), observed[head]
        probe = route(previous, current)
        labels.append((key, 'plus_one', truth, target))
        if probe == 'abstain':
            state = _state(previous, current)
            unresolved.setdefault(state, []).append(truth)
            packet['requests'][key] = _request(state, evidence, key)
            rules[key] = {'disposition': 'abstain'}
        else:
            finding = {'lint': 'lint_violation', 'tests': 'test_regression'}[probe]
            rules[key] = {'disposition': 'finding', 'finding': finding, 'probe': probe}
    if saved is EXPORT:
        return packet
    report = ci._compare(saved, dict(packet, rules=rules), labels)
    if report['disposition'] == 'comparison':
        def correct(arm):
            return sum(r['quality_ppm'] == ci.PPM for r in report[arm]['cases'].values())

        # The delta measures saved responses, not inference. Count collisions
        # before adding case/run bindings; they must not serve as features.
        report['class_delta'] = {
            'net_correct': correct('candidate') - correct('baseline'),
            'eligible': len(labels),
            'conflicting_cases': sum(len(group) for group in unresolved.values() if len(set(group)) > 1),
        }
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--requests', action='store_true')
    mode.add_argument('--compare', action='store_true')
    parser.add_argument('ruff_archive')
    args = parser.parse_args()
    try:
        env = os.environ
        if (env.get('GITHUB_ACTIONS') != 'true' or env.get('GITHUB_REPOSITORY_ID') != '1318044577'
                or env.get('RUNNER_ENVIRONMENT') != 'github-hosted'
                or env.get('RUNNER_OS') != 'Linux' or env.get('RUNNER_ARCH') != 'X64'):
            raise ValueError('runner')
        root = Path(__file__).resolve().parents[1]
        head = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=root,
                                       timeout=5, stderr=subprocess.DEVNULL, text=True).strip()
        if head != env['CI_SOURCE_SHA']:
            raise ValueError('checkout')
        saved = (strict_json_loads(sys.stdin.buffer.read(ci.MAX_BYTES + 1), max_bytes=ci.MAX_BYTES)
                 if args.compare else EXPORT)
        report = comparison(int(env['GITHUB_RUN_ID']), int(env['GITHUB_RUN_ATTEMPT']),
                            env['CI_SOURCE_SHA'], args.ruff_archive, saved)
    except (KeyError, ValueError, RecursionError, OverflowError, OSError, subprocess.SubprocessError):
        report = ci._report('hold', scope='synthetic', reason='invalid_context_or_input')
    print(json.dumps(report, sort_keys=True))
    return 2 if report['disposition'] == 'hold' else 0


if __name__ == '__main__':
    sys.exit(main())
