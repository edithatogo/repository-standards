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
from merge_conflict_verify import VerificationError, run as run_assembly, verify_candidate


FIXTURE = {
    'ancestor': '{"alpha":0,"beta":0}\n',
    'head': '{"alpha":1,"beta":0}\n',
    'base': '{"alpha":0,"beta":2}\n',
}
NONCONFLICTING_FIXTURE = {
    'ancestor': {'head-only.txt': 'original head-side file\n',
                 'base-only.txt': 'original base-side file\n'},
    'head': {'head-only.txt': 'head-side change\n',
             'base-only.txt': 'original base-side file\n'},
    'base': {'head-only.txt': 'original head-side file\n',
             'base-only.txt': 'base-side change\n'},
}
SOURCE_PATHS = ('scripts/integration_baseline.py', 'scripts/merge_conflict_repair.py',
                'scripts/merge_conflict_candidate.py', 'scripts/merge_conflict_batch.py',
                'scripts/merge_conflict_canary.py', 'tests/test_merge_conflict_canary.py',
                'tests/test_merge_conflict_batch.py', 'scripts/merge_conflict_install.py',
                'scripts/merge_conflict_launch.py', 'scripts/bounded_process.py',
                'tests/test_merge_conflict_install.py', 'scripts/merge_conflict_verify.py',
                'tests/test_merge_conflict_verify.py', 'tests/test_merge_conflict_candidate.py')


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


def _tree_oracle(_tree, files, read_blob):
    """Independent expectations for the full invented result, not proposer output."""
    value = json.loads(read_blob('state.json'))
    return {
        'state_intents': (type(value) is dict and set(value) == {'alpha', 'beta'}
                          and all(type(value[key]) is int for key in ('alpha', 'beta'))
                          and value == {'alpha': 1, 'beta': 2}),
        'nonconflicting_files': (read_blob('head-only.txt') == b'head-side change\n'
                                and read_blob('base-only.txt') == b'base-side change\n'),
        'exact_inventory': (set(files) == {'state.json', 'head-only.txt', 'base-only.txt'}
                            and all(entry[:2] == ('100644', 'blob') for entry in files.values())),
    }


def _candidate_diagnostic(path):
    """Keep fixed failure codes after fixture cleanup, never candidate contents."""
    try:
        with path.open('rb') as stream:
            receipt = json.loads(stream.read(4097))
    except (OSError, ValueError, RecursionError):
        receipt = {}
    if type(receipt) is not dict:
        receipt = {}
    disposition = receipt.get('disposition')
    reason = receipt.get('reason', 'unclassified')
    return {
        'disposition': disposition if disposition in (
            'hold', 'repair_candidate', 'native_candidate_tree') else 'unavailable',
        'reason': reason if reason in (
            None, 'git_timeout', 'git_unavailable', 'git_inspection_failed',
            'invalid_allowlist') else 'unclassified',
    }


def _batch_checks(directory, repo, head, base, check, batch, assemble, verifier):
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
    assembled, verified = [], []
    for target, row in zip(targets, summary['targets']):
        if row['id'] != target['id']:
            raise CanaryFailure('batch_target_identity_mismatch')
        path = output / f"{target['id']}.candidate.json"
        arguments = {'repo': Path(target['repo']), 'head': head, 'base': base,
                     'allowed_paths': ['state.json'], 'candidate_sha256': row['receipt_sha256']}
        assembled.append(assemble(**arguments, candidate_path=path,
                                  output=Path(directory) / f"{target['id']}.assembly.json"))
        verified.append(verify_candidate(
            **arguments, candidate_bytes=path.read_bytes(), verifier=verifier,
            verifier_identity='synthetic-full-tree-v1',
            required_checks=['state_intents', 'nonconflicting_files', 'exact_inventory']))
    check('batch_two_trees_assembled', len(assembled) == 2 and all(
        item['disposition'] == 'assembled' for item in assembled))
    check('batch_full_tree_verified', len(verified) == 2 and all(
        item['disposition'] == 'checks_passed' and item['declared_checks_passed'] is True
        and item['checks'] == {'state_intents': True, 'nonconflicting_files': True, 'exact_inventory': True}
        for item in verified))
    check('batch_assembly_tree_bound', all(
        assembly['assembled_tree_sha'] == verification['assembled_tree_sha']
        and assembly['head_sha'] == verification['head_sha'] == head
        and assembly['base_sha'] == verification['base_sha'] == base
        and assembly['candidate_sha256'] == verification['candidate_sha256'] == row['receipt_sha256']
        for assembly, verification, row in zip(assembled, verified, summary['targets'])))
    check('batch_verification_grants_no_authority', all(
        item['requires_independent_verification'] is True
        and all(item[field] is False for field in (
            'remote_freshness_verified', 'evidence_authenticated', 'consumer_suite_verified',
            'sandbox_qualified', 'write_authorized', 'merge_authorized'))
        for item in assembled + verified)
        and all(item['verifier_identity_authenticated'] is False for item in verified))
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
    mixed_valid = (mixed['disposition'] == 'incomplete'
                   and mixed['counts'] == {'candidate': 1, 'hold': 1, 'error': 0, 'not_run': 0}
                   and held['disposition'] == 'hold' and not held['candidate_files'])
    details = None if mixed_valid else {
        name: _candidate_diagnostic(mixed_output / f'{name}.candidate.json')
        for name in ('first', 'second')}
    check('batch_mixed_hold_accounted', mixed_valid, details)
    check('batch_refs_unchanged', [refs(repo), refs(second)] == original_refs)
    return verified[0]['assembled_tree_sha']


def run_canary(revision, *, repair=propose_repair, batch=run_batch, assemble=run_assembly,
               verifier=_tree_oracle):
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
        'fixture_sha256': hashlib.sha256(json.dumps(
            {'state': FIXTURE, 'nonconflicting': NONCONFLICTING_FIXTURE}, sort_keys=True).encode()).hexdigest(),
        'passed': False, 'failure': None, 'checks': {},
        'remote_canary_verified': False, 'model_inference_executed': False,
        'write_authorized': False, 'merge_authorized': False,
    }

    def check(name, value, details=None):
        report['checks'][name] = bool(value)
        if not value:
            if details is not None:
                report['failure_details'] = details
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

            def commit_tree(tree, *parents):
                arguments = [arg for parent in parents for arg in ('-p', parent)]
                return git('commit-tree', tree, *arguments, '-m', 'invented fixture')

            def commit(content, *parents, phase='head'):
                entries = []
                for path, value in sorted({'state.json': content, **NONCONFLICTING_FIXTURE[phase]}.items()):
                    blob = git('hash-object', '-w', '--stdin', data=value)
                    entries.append(f'100644 blob {blob}\t{path}\n')
                return commit_tree(git('mktree', data=''.join(entries)), *parents)

            def transaction(expected_base, expected_head, candidate):
                return git('update-ref', '--stdin', required=False, data=(
                    'start\n'
                    f'verify refs/heads/main {expected_base}\n'
                    f'update refs/heads/feature {candidate} {expected_head}\n'
                    'prepare\ncommit\n'))

            git('init', '--bare', '--initial-branch=main', '--template=', '--object-format=sha1')
            ancestor = commit(FIXTURE['ancestor'], phase='ancestor')
            head = commit(FIXTURE['head'], ancestor)
            base = commit(FIXTURE['base'], ancestor, phase='base')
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
            verified_tree = _batch_checks(directory, repo, head, base, check, batch, assemble, verifier)
            candidate = commit_tree(verified_tree, head, base)
            check('candidate_uses_verified_tree', git('rev-parse', f'{candidate}^{{tree}}') == verified_tree)
            check('candidate_parents_bound', git('rev-list', '--parents', '-n', '1', candidate)
                  .split()[1:] == [head, base])
            check('transaction_applied', transaction(base, head, candidate).returncode == 0)
            check('main_unchanged', git('rev-parse', 'refs/heads/main') == base)
            check('transaction_preserves_nonconflicting_files',
                  git('show', 'refs/heads/feature:head-only.txt') == 'head-side change'
                  and git('show', 'refs/heads/feature:base-only.txt') == 'base-side change')
            stable_refs = git('show-ref')
            check('repeat_apply_refused', transaction(base, head, candidate).returncode != 0
                  and git('show-ref') == stable_refs)
            compensation = commit_tree(git('rev-parse', f'{head}^{{tree}}'), candidate)
            check('rollback_restored_tree', transaction(base, candidate, compensation).returncode == 0
                  and git('rev-parse', f'{compensation}^{{tree}}') == git('rev-parse', f'{head}^{{tree}}'))
            later = commit('{"alpha":3,"beta":0}\n', compensation)
            git('update-ref', 'refs/heads/feature', later, compensation)
            stable_refs = git('show-ref')
            check('stale_compensation_refused', transaction(base, candidate, compensation).returncode != 0
                  and git('show-ref') == stable_refs)
            new_base = commit('{"alpha":0,"beta":4}\n', base, phase='base')
            git('update-ref', 'refs/heads/main', new_base, base)
            stable_refs = git('show-ref')
            check('stale_base_refused', transaction(base, later, compensation).returncode != 0
                  and git('show-ref') == stable_refs)
            # Bind the receipt to the actual verified/applied blob, not the
            # separately exercised direct proposal or normalized text output.
            applied_blob = subprocess.check_output(
                ['git', '-C', str(repo), 'cat-file', 'blob', candidate + ':state.json'],
                env=env, stderr=subprocess.DEVNULL, timeout=15)
            report['candidate_sha256'] = hashlib.sha256(applied_blob).hexdigest()
            report['assembled_tree_sha'] = verified_tree
            report['candidate_commit_sha'] = candidate
            report['passed'] = True
    except CanaryFailure as error:
        report['failure'] = str(error)
    except (ValueError, TypeError, KeyError, OSError, subprocess.SubprocessError):
        report['failure'] = 'canary_execution_failed'
    return report


def run_installed_canary(revision, *, verifier=_tree_oracle):
    """Run the same independent two-store oracles through an installed launcher."""
    import bounded_process
    from merge_conflict_install import install

    root = Path(__file__).absolute().parents[1]
    batch_invocations = assembly_invocations = 0
    with tempfile.TemporaryDirectory(prefix='installed-merge-canary-') as directory:
        installation = Path(directory) / 'tool'
        installed = install(source_root=root, revision=revision, destination=installation,
                            git_path=Path(shutil.which('git')).resolve())
        # The fixed wrapper preserves both documented command outcomes in its
        # bounded output; unexpected exits still fail the native process. The
        # launcher itself requires -I -S -B and performs its normal verification.
        wrapper = ('import runpy,sys\n'
                   'code=runpy.run_path(sys.argv[1])["main"](sys.argv[2:])\n'
                   'if type(code) is not int or code not in (0,2): raise SystemExit(1)\n'
                   'print("installed_exit="+str(code))\n')

        def invoke(command, arguments):
            raw = bounded_process.run_bounded(
                [sys.executable, '-I', '-S', '-B', '-c', wrapper,
                 str(installation / 'scripts/merge_conflict_launch.py'),
                 '--installation-sha256', installed['manifest_sha256'], command, *arguments],
                env=_environment(), limit=4096, timeout=60, cwd=directory)
            lines = raw.splitlines()
            if len(lines) != 2 or lines[-1] not in (b'installed_exit=0', b'installed_exit=2'):
                raise ValueError('installed_dispatch_refused')
            return lines

        def installed_batch(*, manifest_path, output_dir):
            nonlocal batch_invocations
            batch_invocations += 1
            existed = output_dir.exists()
            try:
                lines = invoke('batch', ['--manifest', str(manifest_path), '--output-dir', str(output_dir)])
                if existed or not (output_dir / 'summary.json').is_file():
                    raise BatchError('installed_dispatch_refused')
                summary = json.loads((output_dir / 'summary.json').read_bytes())
                expected = b'installed_exit=0' if summary['disposition'] == 'candidates_produced' else b'installed_exit=2'
                if lines[-1] != expected:
                    raise BatchError('installed_exit_mismatch')
                return summary
            except (bounded_process.ProcessError, OSError, ValueError, KeyError):
                raise BatchError('installed_dispatch_refused') from None

        def installed_assembly(*, repo, head, base, allowed_paths, candidate_path, candidate_sha256, output):
            nonlocal assembly_invocations
            assembly_invocations += 1
            existed = output.exists()
            try:
                arguments = ['--repo', str(repo), '--head', head, '--base', base,
                             '--candidate', str(candidate_path), '--candidate-sha256', candidate_sha256,
                             '--output', str(output)]
                for path in allowed_paths:
                    arguments.extend(['--allow-path', path])
                lines = invoke('assemble', arguments)
                if (existed or lines[-1] != b'installed_exit=0' or not output.is_file()
                        or json.loads(lines[0])['disposition'] != 'assembled'):
                    raise VerificationError('installed_assembly_refused')
                return json.loads(output.read_bytes())
            except (bounded_process.ProcessError, OSError, ValueError, KeyError):
                raise VerificationError('installed_assembly_refused') from None

        report = run_canary(revision, batch=installed_batch, assemble=installed_assembly,
                            verifier=verifier)
        report.update(installed_form_verified=(report['passed'] and batch_invocations == 3
                                              and assembly_invocations == 2),
                      installed_batch_invocations=batch_invocations,
                      installed_assembly_invocations=assembly_invocations,
                      installation_manifest_sha256=installed['manifest_sha256'],
                      installation_payload_files=installed['payload_files'],
                      installation_python_version=installed['python_version'],
                      installation_git_version=installed['git_version'],
                      installation_runtime_binary_sha256=installed['runtime_binary_sha256'])
        if not report['installed_form_verified']:
            report.update(passed=False, failure='installed_form_not_verified')
    report['installation_released'] = not installation.exists()
    if not report['installation_released']:
        report.update(passed=False, failure='installation_cleanup_failed')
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
    parser.add_argument('--installed-form', action='store_true')
    args = parser.parse_args()
    binding = source_binding(args.revision)
    if not binding['source_bytes_match_revision']:
        report = {'schema_version': 1, 'scope': 'synthetic_disposable_local_git',
                  'source_revision': args.revision, 'passed': False, 'failure': 'source_revision_mismatch',
                  'write_authorized': False, 'merge_authorized': False, 'remote_canary_verified': False,
                  'model_inference_executed': False}
    else:
        try:
            report = run_installed_canary(args.revision) if args.installed_form else run_canary(args.revision)
        except (ValueError, TypeError, KeyError, OSError):
            report = {'schema_version': 1, 'scope': 'synthetic_disposable_local_git',
                      'source_revision': args.revision, 'passed': False, 'failure': 'installed_canary_failed',
                      'write_authorized': False, 'merge_authorized': False, 'remote_canary_verified': False,
                      'model_inference_executed': False}
    report.update(binding, python_version=sys.version.split()[0])
    try:
        save_report(args.output, report)
    except (OSError, ValueError):
        print('canary_report_output_refused', file=sys.stderr)
        return 2
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    sys.exit(main())
