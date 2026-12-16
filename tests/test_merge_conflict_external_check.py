"""Boundary and counterexample tests for the fixed external synthetic checker."""

import copy
import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest import mock

import merge_conflict_external_check as external
import merge_conflict_external_probe as probe


DATA = {'base-only.txt': b'base-side change\n',
        'head-only.txt': b'head-side change\n',
        'state.json': b'{"alpha":1,"beta":2}\n'}


def fixture(data=None):
    data = DATA if data is None else data
    entries, tree = {}, bytearray()
    for name, raw in sorted(data.items()):
        oid = hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()
        entries[name] = ('100644', 'blob', oid)
        tree.extend(b'100644 ' + name.encode() + b'\0' + bytes.fromhex(oid))
    return (hashlib.sha1(b'tree ' + str(len(tree)).encode() + b'\0' + tree).hexdigest(),
            entries, data.__getitem__)


class DockerFixture:
    """Protocol fake; its outputs never constitute native qualification evidence."""
    def __init__(self, *, mutation=None, lost_create=False, cleanup_failure=False):
        self.calls, self.item = [], None
        self.mutation = mutation
        self.lost_create, self.cleanup_failure = lost_create, cleanup_failure
        self.identifier, self.image_id = 'd' * 64, 'sha256:' + 'e' * 64

    def __call__(self, args, **kwargs):
        self.calls.append(args)
        if args[:2] == ['image', 'inspect']:
            return json.dumps({'Id': self.image_id, 'RepoDigests': [external.IMAGE],
                               'Config': {'Env': ['PATH=/usr/bin', 'PYTHON_VERSION=3.15.2']}}).encode()
        if args[0] == 'ps':
            return self.identifier.encode() if self.item else b''
        if args[0] == 'create':
            name = args[args.index('--name') + 1]
            owner = args[args.index('--label') + 1].split('=', 1)[1]
            mounts = []
            for index, value in enumerate(args):
                if value == '--mount':
                    selected = dict(part.split('=', 1) for part in args[index + 1].split(',') if '=' in part)
                    mounts.append({'Destination': selected['dst'], 'Source': selected['src'],
                                   'Type': 'bind', 'RW': False})
            self.view = Path(next(row['Source'] for row in mounts if row['Destination'] == '/candidate'))
            self.item = {'Id': self.identifier, 'Name': '/' + name, 'Image': self.image_id,
                         'Config': {'Labels': {external.OWNER_LABEL: owner}, 'User': '65534:65534',
                                    'Env': ['PATH=/usr/bin', 'PYTHON_VERSION=3.15.2', *external.CONTAINER_ENV],
                                    'Entrypoint': ['python'],
                                    'Cmd': ['-I', '-S', '-B', '/check.py'] + (['--deadline'] if args[-1] == '--deadline' else [])},
                         'HostConfig': {'NetworkMode': 'none', 'ReadonlyRootfs': True, 'Privileged': False,
                                        'CapDrop': ['ALL'], 'CapAdd': None, 'SecurityOpt': ['no-new-privileges'],
                                        'Memory': 268435456, 'MemorySwap': 268435456, 'PidsLimit': 32,
                                        'NanoCpus': 1000000000, 'IpcMode': 'none', 'PidMode': '',
                                        'Devices': [], 'DeviceRequests': None, 'LogConfig': {'Type': 'none'},
                                        'Tmpfs': {'/tmp': 'rw,noexec,nosuid,nodev,size=16m,mode=1777'}},
                         'State': {'Status': 'created', 'Running': False, 'OOMKilled': False,
                                   'ExitCode': 0, 'Error': ''}, 'Mounts': mounts}
            if self.mutation:
                self.mutation(self.item)
            if self.lost_create:
                raise external.bounded_process.ProcessError('process_unavailable')
            return self.identifier.encode()
        if args[0] == 'inspect':
            return json.dumps([self.item]).encode()
        if args[0] == 'start':
            if self.item['Config']['Cmd'][-1] == '--deadline':
                self.item['State'].update(Status='running', Running=True)
                raise external.bounded_process.ProcessTimeout('process_timeout')
            self.item['State'].update(Status='exited', Running=False)
            raw = (self.view / 'inputs.json').read_bytes()
            manifest = json.loads(raw)
            contents = {name: (self.view / name).read_bytes() for name in DATA}
            return json.dumps({'schema_version': 1, 'tree_sha': manifest['tree_sha'],
                               'manifest_sha256': hashlib.sha256(raw).hexdigest(),
                               'check_source_sha256': manifest['check_source_sha256'],
                               'checks': probe.evaluate(contents),
                               'controls': {name: True for name in external.CONTROLS}}).encode()
        if args[0] == 'rm':
            if self.cleanup_failure:
                raise external.bounded_process.ProcessError('process_unavailable')
            self.item = None
            return b''
        raise AssertionError('unexpected Docker command')


class ExternalCheckBoundaryTests(unittest.TestCase):
    def test_real_verifier_immutable_view_reaches_the_external_capture(self):
        snapshots = []
        def check(tree, files, read_blob):
            snapshot = external.capture(tree, files, read_blob)
            snapshots.append(snapshot)
            return probe.evaluate(snapshot['contents'])
        receipt = external.canary.run_canary('a' * 40, verifier=check)
        self.assertTrue(receipt['passed'], receipt)
        self.assertEqual(len(snapshots), 2)
        self.assertEqual({snapshot['tree_sha'] for snapshot in snapshots},
                         {receipt['assembled_tree_sha']})

    def test_snapshot_binds_complete_tree_and_each_exact_blob(self):
        tree, entries, read = fixture()
        snapshot = external.capture(tree, entries, read)
        self.assertEqual(snapshot['tree_sha'], tree)
        self.assertEqual(snapshot['contents'], DATA)
        self.assertEqual(set(snapshot['files']), set(DATA))
        for name, raw in DATA.items():
            self.assertEqual(snapshot['files'][name]['sha256'], hashlib.sha256(raw).hexdigest())

    def test_wrong_tree_extra_path_link_mode_and_swapped_blob_are_refused(self):
        tree, entries, read = fixture()
        variants = [(('f' * 40), entries), (tree, dict(entries, extra=('100644', 'blob', 'a' * 40)))]
        for mode in ['120000', '100755', '160000']:
            altered = dict(entries)
            altered['state.json'] = (mode, 'blob', entries['state.json'][2])
            variants.append((tree, altered))
        altered = dict(entries)
        altered['state.json'] = ('100644', 'blob', 'b' * 40)
        variants.append((tree, altered))
        for selected_tree, inventory in variants:
            with self.subTest(tree=selected_tree, inventory=inventory):
                with self.assertRaises(external.ExternalCheckError):
                    external.capture(selected_tree, inventory, read)

    def test_checker_is_type_sensitive_and_preserves_both_clean_files(self):
        self.assertTrue(all(probe.evaluate(DATA).values()))
        for state in [b'{"alpha":true,"beta":2}', b'{"alpha":1.0,"beta":2}',
                      b'{"alpha":1,"beta":0}', b'{"alpha":0,"alpha":1,"beta":2}']:
            changed = dict(DATA, **{'state.json': state})
            self.assertFalse(probe.evaluate(changed)['state_intents'])
        self.assertFalse(probe.evaluate(dict(DATA, **{'head-only.txt': b'old\n'}))['nonconflicting_files'])
        self.assertFalse(probe.evaluate(dict(DATA, extra=b'extra'))['exact_inventory'])

    def test_native_cli_gets_only_fixed_environment_and_empty_docker_config(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Path(directory)
            with mock.patch.dict(os.environ, {'GITHUB_TOKEN': 'invented-host-marker',
                                             'DOCKER_HOST': 'tcp://untrusted.invalid:2375'}), \
                    mock.patch.object(external.bounded_process, 'run_bounded', return_value=b'ok') as run:
                self.assertEqual(external.native(['version'], config=config), b'ok')
            args, kwargs = run.call_args
            self.assertEqual(args[0][:3], ['docker', '--config', str(config)])
            self.assertEqual(set(kwargs['env']), {'PATH', 'LC_ALL', 'HOME'})
            self.assertEqual(kwargs['env']['HOME'], str(config))
            self.assertEqual(kwargs['limit'], external.MAX_REPORT)
            self.assertNotIn('invented-host-marker', repr(run.call_args))

    def test_pinned_image_and_two_readonly_mounts_have_no_execution_escape_options(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            args = external.container_args('merge-check-fixed', 'a' * 32, root / 'view', root / 'check.py')
            for value in ['--network=none', '--read-only', '--cap-drop=ALL', '--pull=never',
                          '--security-opt=no-new-privileges', '--user=65534:65534',
                          '--pids-limit=32', '--memory=256m', '--memory-swap=256m', '--cpus=1',
                          '--ipc=none', '--log-driver=none']:
                self.assertIn(value, args)
            self.assertEqual(args.count('--mount'), 2)
            self.assertEqual(args[-6:], ['python', external.IMAGE, '-I', '-S', '-B', '/check.py'])

    def test_report_binding_missing_control_nonboolean_and_invented_check_fail_closed(self):
        expected = {'tree_sha': 'a' * 40, 'manifest_sha256': 'b' * 64, 'check_source_sha256': 'c' * 64}
        report = dict(expected, schema_version=1, checks={name: True for name in external.CHECKS},
                      controls={name: True for name in external.CONTROLS})
        self.assertEqual(external.verify_report(report, expected), report['checks'])
        mutants = []
        for key in expected:
            mutant = copy.deepcopy(report)
            mutant[key] = 'd' * len(expected[key])
            mutants.append(mutant)
        mutant = copy.deepcopy(report)
        mutant['controls'].pop(next(iter(external.CONTROLS)))
        mutants.append(mutant)
        mutant = copy.deepcopy(report)
        mutant['controls'][external.CONTROLS[0]] = 1
        mutants.append(mutant)
        mutant = copy.deepcopy(report)
        mutant['checks']['unselected'] = True
        mutants.append(mutant)
        mutant = copy.deepcopy(report)
        mutant['write_authorized'] = True
        mutants.append(mutant)
        for mutant in mutants:
            with self.subTest(mutant=mutant):
                with self.assertRaises(external.ExternalCheckError):
                    external.verify_report(mutant, expected)

    def test_zero_exit_is_not_a_check_receipt_and_payload_errors_are_not_echoed(self):
        for raw in [b'', b'{}', b'{"schema_version":1,"schema_version":1}',
                    b'invented private provider output']:
            with self.subTest(raw=raw):
                with self.assertRaises(external.ExternalCheckError) as error:
                    external.decode_report(raw)
                self.assertNotIn('invented private', str(error.exception))

    def test_cleanup_recovery_requires_matching_owner_before_deletion(self):
        calls = []
        identifier = 'd' * 64
        def command(args, **_):
            calls.append(args)
            if args[0] == 'ps':
                return identifier.encode()
            if args[0] == 'inspect':
                return json.dumps([{'Id': identifier, 'Name': '/merge-check-fixed',
                                    'Config': {'Labels': {external.OWNER_LABEL: 'foreign'}}}]).encode()
            self.fail('foreign container must not be deleted')
        with self.assertRaises(external.ExternalCheckError):
            external.recover_remove('merge-check-fixed', 'a' * 32, command=command)
        self.assertFalse(any(args[0] == 'rm' for args in calls))

    def test_owned_container_is_checked_before_start_and_removed_after_bound_result(self):
        command = DockerFixture()
        result = external.execute(external.capture(*fixture()), b'fixed checker bytes', command=command)
        self.assertTrue(all(result['checks'].values()))
        self.assertTrue(result['container_removed'])
        self.assertIsNone(command.item)
        self.assertFalse(command.view.parent.exists())
        self.assertEqual(sum(args[0] == 'start' for args in command.calls), 1)
        self.assertEqual(sum(args[0] == 'rm' for args in command.calls), 1)

    def test_weakened_actual_container_configuration_never_starts(self):
        mutants = [lambda item: item['HostConfig'].update(NetworkMode='host'),
                   lambda item: item['HostConfig'].update(ReadonlyRootfs=False),
                   lambda item: item['HostConfig'].update(PidsLimit=0),
                   lambda item: item['HostConfig'].update(LogConfig=None),
                   lambda item: item['Config']['Env'].append('GITHUB_TOKEN=invented-host-marker'),
                   lambda item: item['Mounts'][0].update(RW=True),
                   lambda item: item.update(Image='sha256:' + 'f' * 64),
                   lambda item: item.update(HostConfig=None)]
        for mutation in mutants:
            command = DockerFixture(mutation=mutation)
            with self.subTest(mutation=mutation):
                with self.assertRaises(external.ExternalCheckError):
                    external.execute(external.capture(*fixture()), b'fixed checker bytes', command=command)
                self.assertFalse(any(args[0] == 'start' for args in command.calls))
                self.assertIsNone(command.item)

    def test_malformed_image_inspection_is_a_fixed_refusal_before_create(self):
        for field, value in [('Config', None), ('RepoDigests', None), ('Id', True)]:
            command = DockerFixture()
            def malformed(args, **kwargs):
                raw = command(args, **kwargs)
                if args[:2] == ['image', 'inspect']:
                    item = json.loads(raw)
                    item[field] = value
                    return json.dumps(item).encode()
                return raw
            with self.subTest(field=field):
                with self.assertRaises(external.ExternalCheckError):
                    external.execute(external.capture(*fixture()), b'fixed checker bytes', command=malformed)
                self.assertFalse(any(args[0] == 'create' for args in command.calls))

    def test_lost_create_reply_recovers_only_owned_container_and_never_passes(self):
        command = DockerFixture(lost_create=True)
        with self.assertRaises(external.bounded_process.ProcessError):
            external.execute(external.capture(*fixture()), b'fixed checker bytes', command=command)
        self.assertIsNone(command.item)
        self.assertEqual(sum(args[0] == 'rm' for args in command.calls), 1)

    def test_unavailable_source_fails_before_docker_and_grants_no_authority(self):
        with mock.patch.object(external, 'native') as native:
            receipt = external.run('main')
        self.assertFalse(receipt['passed'])
        native.assert_not_called()
        for key in ['consumer_suite_verified', 'sandbox_qualified', 'evidence_authenticated',
                    'model_inference_executed', 'write_authorized', 'merge_authorized']:
            self.assertIs(receipt[key], False)

    def test_successful_protocol_fixture_still_grants_no_general_authority(self):
        checker = Path(probe.__file__).read_bytes()
        sources = {'scripts/merge_conflict_external_probe.py': hashlib.sha256(checker).hexdigest()}
        def installed(revision, *, verifier):
            for _ in range(2):
                self.assertTrue(all(verifier(*fixture()).values()))
            return {'passed': True, 'source_revision': revision, 'installed_form_verified': True,
                    'installation_released': True, 'checks': {str(n): True for n in range(24)}}
        def execution(snapshot, _checker, **kwargs):
            if kwargs.get('deadline'):
                return {'deadline_cutoff_observed': True}
            return {'checks': probe.evaluate(snapshot['contents'])}
        with mock.patch.object(external, 'source_binding', return_value=sources), \
                mock.patch.object(external.canary, 'run_installed_canary', side_effect=installed), \
                mock.patch.object(external, 'execute', side_effect=execution), \
                mock.patch.dict(os.environ, {'MERGE_CHECK_HOST_ONLY': 'synthetic-host-marker'}):
            receipt = external.run('a' * 40)
        self.assertTrue(receipt['passed'])
        for key in ['consumer_suite_verified', 'sandbox_qualified', 'evidence_authenticated',
                    'model_inference_executed', 'write_authorized', 'merge_authorized']:
            self.assertIs(receipt[key], False)
        self.assertEqual(receipt['source_sha256'], sources)

    def test_cleanup_failure_overrides_a_nominal_success(self):
        command = DockerFixture(cleanup_failure=True)
        with self.assertRaisesRegex(external.ExternalCheckError, '^container_cleanup_failed$'):
            external.execute(external.capture(*fixture()), b'fixed checker bytes', command=command)

    def test_deadline_requires_elapsed_cutoff_and_still_running_owned_probe_then_cleanup(self):
        command = DockerFixture()
        clock = iter([10.0, 12.01])
        result = external.execute(external.capture(*fixture()), b'fixed checker bytes',
                                  command=command, deadline=True, clock=lambda: next(clock))
        self.assertTrue(result['deadline_cutoff_observed'])
        self.assertIsNone(command.item)
        command = DockerFixture()
        clock = iter([10.0, 10.01])
        with self.assertRaisesRegex(external.ExternalCheckError, '^deadline_not_observed$'):
            external.execute(external.capture(*fixture()), b'fixed checker bytes',
                             command=command, deadline=True, clock=lambda: next(clock))
        self.assertIsNone(command.item)

    def test_delayed_command_failure_is_not_evidence_of_a_deadline(self):
        fixture_command = DockerFixture()
        def command(args, **kwargs):
            if args[0] == 'start':
                fixture_command.item['State'].update(Status='running', Running=True)
                raise external.bounded_process.ProcessError('process_unavailable')
            return fixture_command(args, **kwargs)
        clock = iter([10.0, 11.86])
        with self.assertRaises(external.bounded_process.ProcessError):
            external.execute(external.capture(*fixture()), b'fixed checker bytes',
                             command=command, deadline=True, clock=lambda: next(clock))
        self.assertIsNone(fixture_command.item)


if __name__ == '__main__':
    unittest.main()
