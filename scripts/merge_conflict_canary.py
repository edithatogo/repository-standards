#!/usr/bin/env python3
"""Exercise real Git conflict/repair/CAS/rollback on invented local objects only."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

from integration_baseline import merge_preview
from merge_conflict_batch import BatchError, run as run_batch
from merge_conflict_repair import propose_repair, validate_candidate


FIXTURE = {
    'ancestor': '{"alpha":0,"beta":0}\n',
    'head': '{"alpha":1,"beta":0}\n',
    'base': '{"alpha":0,"beta":2}\n',
}
SOURCE_PATHS = ('scripts/integration_baseline.py', 'scripts/merge_conflict_repair.py',
                'scripts/merge_conflict_candidate.py', 'scripts/merge_conflict_batch.py',
                'scripts/merge_conflict_canary.py', 'tests/test_merge_conflict_canary.py',
                'tests/test_merge_conflict_batch.py')


class CanaryFailure(ValueError):
    pass


def _environment():
    env = {key: os.environ[key] for key in ('PATH', 'SYSTEMROOT', 'WINDIR') if key in os.environ}
    env.update(GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL=os.devnull,
               GIT_TERMINAL_PROMPT='0', GIT_NO_REPLACE_OBJECTS='1',
               GIT_ATTR_NOSYSTEM='1', GIT_NO_LAZY_FETCH='1', LC_ALL='C',
               GIT_AUTHOR_NAME='Synthetic fixture', GIT_AUTHOR_EMAIL='fixture@example.invalid',
               GIT_COMMITTER_NAME='Synthetic fixture', GIT_COMMITTER_EMAIL='fixture@example.invalid',
               GIT_AUTHOR_DATE='2026-01-01T00:00:00Z', GIT_COMMITTER_DATE='2026-01-01T00:00:00Z')
    return env


def _batch_checks(directory, repo, head, base, check, batch):
    """Exercise the central command only against the two invented local stores."""
    second = Path(directory) / 'second.git'
    shutil.copytree(repo, second)
    targets = [{'id': name, 'repo': str(store), 'head': head, 'base': base,
                'allowed_paths': ['state.json']}
               for name, store in (('first', repo), ('second', second))]

    def refs(store):
        observed = subprocess.run(['git', '-C', str(store), 'show-ref'],
                                  capture_output=True, timeout=15, env=_environment())
        if observed.returncode:
            raise CanaryFailure('batch_fixture_refs_unavailable')
        return observed.stdout

    original_refs = [refs(repo), refs(second)]
    manifest = Path(directory) / 'batch.json'
    manifest.write_text(json.dumps({'schema_version': 1, 'targets': targets}), encoding='utf-8')
    output = Path(directory) / 'batch-results'
    summary = batch(manifest_path=manifest, output_dir=output)
    check('batch_two_candidates', summary['disposition'] == 'candidates_produced'
          and summary['counts'] == {'candidate': 2, 'hold': 0, 'error': 0, 'not_run': 0})
    receipts = [json.loads((output / f'{name}.candidate.json').read_bytes())
                for name in ('first', 'second')]
    documents = [json.loads(receipt['candidate_files'][0]['content']) for receipt in receipts]
    check('batch_both_intents_preserved', all(
        receipt['disposition'] == 'repair_candidate'
        and type(document) is dict and set(document) == {'alpha', 'beta'}
        and all(type(document[key]) is int for key in ('alpha', 'beta'))
        and document == {'alpha': 1, 'beta': 2}
        for receipt, document in zip(receipts, documents)))
    check('batch_grants_no_authority', summary['evidence_authenticated'] is False
          and summary['remote_freshness_verified'] is False
          and set(summary['authority']) == {'download_authorized', 'inference_authorized',
                                            'admission_authorized', 'promotion_authorized',
                                            'write_authorized', 'merge_authorized'}
          and all(value is False for value in summary['authority'].values()))
    before = {path.name: path.read_bytes() for path in output.iterdir()}
    refused = False
    try:
        batch(manifest_path=manifest, output_dir=output)
    except BatchError:
        refused = True
    check('batch_repeat_output_refused', refused
          and {path.name: path.read_bytes() for path in output.iterdir()} == before)
    targets[1]['allowed_paths'] = []
    manifest.write_text(json.dumps({'schema_version': 1, 'targets': targets}), encoding='utf-8')
    mixed_output = Path(directory) / 'batch-mixed-results'
    mixed = batch(manifest_path=manifest, output_dir=mixed_output)
    held = json.loads((mixed_output / 'second.candidate.json').read_bytes())
    check('batch_mixed_hold_accounted', mixed['disposition'] == 'incomplete'
          and mixed['counts'] == {'candidate': 1, 'hold': 1, 'error': 0, 'not_run': 0}
          and held['disposition'] == 'hold' and not held['candidate_files'])
    check('batch_refs_unchanged', [refs(repo), refs(second)] == original_refs)


def run_canary(revision, *, repair=propose_repair, batch=run_batch):
    """Compose the real local primitives; this is not a remote writer canary.

    The callbacks exist for counterexample tests. Their output is validated
    and compared with separate explicit behavioral oracles before any local ref
    update. No input repository, arbitrary command, token or network is accepted.
    """
    if not isinstance(revision, str) or not re.fullmatch(r'[0-9a-f]{40}', revision):
        raise ValueError('immutable_revision_required')
    report = {
        'schema_version': 1, 'scope': 'synthetic_disposable_local_git',
        'source_revision': revision,
        'fixture_sha256': hashlib.sha256(json.dumps(FIXTURE, sort_keys=True).encode()).hexdigest(),
        'passed': False, 'failure': None, 'checks': {},
        'remote_canary_verified': False, 'model_inference_executed': False,
        'write_authorized': False, 'merge_authorized': False,
    }

    def check(name, value):
        report['checks'][name] = bool(value)
        if not value:
            raise CanaryFailure(name)

    try:
        with tempfile.TemporaryDirectory(prefix='synthetic-merge-') as directory:
            repo = Path(directory) / 'objects.git'
            repo.mkdir()
            env = _environment()

            def git(*args, data='', required=True):
                result = subprocess.run(['git', '-C', str(repo), *args], input=data,
                                        capture_output=True, text=True, timeout=15, env=env)
                if required and result.returncode:
                    raise CanaryFailure('native_git_failed')
                return result.stdout.strip() if required else result

            def commit(content, *parents):
                blob = git('hash-object', '-w', '--stdin', data=content)
                tree = git('mktree', data=f'100644 blob {blob}\tstate.json\n')
                arguments = [arg for parent in parents for arg in ('-p', parent)]
                return git('commit-tree', tree, *arguments, '-m', 'invented fixture')

            def transaction(expected_base, expected_head, candidate):
                return git('update-ref', '--stdin', required=False, data=(
                    'start\n'
                    f'verify refs/heads/main {expected_base}\n'
                    f'update refs/heads/feature {candidate} {expected_head}\n'
                    'prepare\ncommit\n'))

            git('init', '--bare', '--initial-branch=main', '--template=', '--object-format=sha1')
            ancestor = commit(FIXTURE['ancestor'])
            head = commit(FIXTURE['head'], ancestor)
            base = commit(FIXTURE['base'], ancestor)
            git('update-ref', 'refs/heads/main', base)
            git('update-ref', 'refs/heads/feature', head)
            original_refs = git('show-ref')
            native = merge_preview(repo, head, base)
            check('native_conflict_observed', native['disposition'] == 'unresolved_conflict')
            check('preview_did_not_mutate_refs', git('show-ref') == original_refs)
            inputs = dict(path='state.json', allowed_paths=['state.json'],
                          **{key: value.encode() for key, value in FIXTURE.items()})
            proposed = repair(**inputs)
            if type(proposed) is not dict or proposed.get('disposition') != 'candidate':
                raise CanaryFailure('candidate_unavailable')
            validated = validate_candidate(proposed.get('candidate'), **inputs)
            check('candidate_input_binding', validated['disposition'] == 'candidate')
            content = validated['candidate']['content']
            observed = json.loads(content) if content is not None else None
            check('both_intents_preserved', type(observed) is dict
                  and set(observed) == {'alpha', 'beta'}
                  and all(type(observed[key]) is int for key in ('alpha', 'beta'))
                  and observed == {'alpha': 1, 'beta': 2})
            check('proposal_grants_no_authority', validated['write_authorized'] is False
                  and validated['merge_authorized'] is False)
            _batch_checks(directory, repo, head, base, check, batch)
            candidate = commit(content, head, base)
            check('candidate_parents_bound', git('rev-list', '--parents', '-n', '1', candidate)
                  .split()[1:] == [head, base])
            check('transaction_applied', transaction(base, head, candidate).returncode == 0)
            check('main_unchanged', git('rev-parse', 'refs/heads/main') == base)
            stable_refs = git('show-ref')
            check('repeat_apply_refused', transaction(base, head, candidate).returncode != 0
                  and git('show-ref') == stable_refs)
            compensation = commit(FIXTURE['head'], candidate)
            check('rollback_restored_tree', transaction(base, candidate, compensation).returncode == 0
                  and git('rev-parse', f'{compensation}^{{tree}}') == git('rev-parse', f'{head}^{{tree}}'))
            later = commit('{"alpha":3,"beta":0}\n', compensation)
            git('update-ref', 'refs/heads/feature', later, compensation)
            stable_refs = git('show-ref')
            check('stale_compensation_refused', transaction(base, candidate, compensation).returncode != 0
                  and git('show-ref') == stable_refs)
            new_base = commit('{"alpha":0,"beta":4}\n', base)
            git('update-ref', 'refs/heads/main', new_base, base)
            stable_refs = git('show-ref')
            check('stale_base_refused', transaction(base, later, compensation).returncode != 0
                  and git('show-ref') == stable_refs)
            report['candidate_sha256'] = hashlib.sha256(content.encode()).hexdigest()
            report['passed'] = True
    except CanaryFailure as error:
        report['failure'] = str(error)
    except (ValueError, TypeError, KeyError, OSError, subprocess.SubprocessError):
        report['failure'] = 'canary_execution_failed'
    return report


def source_binding(revision):
    """Verify the executed source bytes, including the independent canary oracle."""
    root = Path(__file__).resolve().parents[1]
    manifest, matches = {}, True
    for path in SOURCE_PATHS:
        raw = (root / path).read_bytes()
        manifest[path] = hashlib.sha256(raw).hexdigest()
        expected = subprocess.run(['git', '-C', str(root), 'show', f'{revision}:{path}'],
                                  capture_output=True, timeout=15, env=_environment())
        matches = matches and expected.returncode == 0 and expected.stdout == raw
    return {'source_sha256': manifest, 'source_bytes_match_revision': matches}


def save_report(path, report):
    """Create a private new receipt outside the checkout, never replace a file."""
    root = Path(__file__).resolve().parents[1]
    if path.parent.resolve().is_relative_to(root):
        raise ValueError('report_must_be_outside_checkout')
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(descriptor, 'w', encoding='utf-8') as output:
        output.write(json.dumps(report, indent=2, sort_keys=True) + '\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--revision', required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    report = run_canary(args.revision)
    report.update(source_binding(args.revision), python_version=sys.version.split()[0])
    if not report['source_bytes_match_revision']:
        report.update(passed=False, failure='source_revision_mismatch')
    try:
        save_report(args.output, report)
    except (OSError, ValueError):
        print('canary_report_output_refused', file=sys.stderr)
        return 2
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    sys.exit(main())
