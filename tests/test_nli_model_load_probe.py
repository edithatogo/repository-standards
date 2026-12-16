"""Fake native runtimes prove load-only behavior; no models or inference run."""

import copy
import hashlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import nli_model_load_probe as load_probe


class FakeOptions:
    def register_custom_ops_library(self, *_):
        raise AssertionError('custom operations must never be registered')


class FakeTokenizer:
    def encode(self, *_):
        raise AssertionError('tokenization/inference must never be requested')

    def encode_batch(self, *_):
        raise AssertionError('tokenization/inference must never be requested')


class ModelLoadProbeTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='nli-load-probe-')
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.installed = self.root / 'installed'
        self.installed.mkdir()
        (self.installed / 'invented-native.so').write_bytes(b'invented fixture, never imported')
        self.assets = self.root / 'assets'
        self.assets.mkdir()
        config = {'model_type': 'roberta', 'architectures': ['RobertaForSequenceClassification'],
                  'id2label': {'0': 'contradiction', '1': 'entailment', '2': 'neutral'},
                  'label2id': {'contradiction': 0, 'entailment': 1, 'neutral': 2}}
        self.contents = {'config.json': json.dumps(config).encode(),
                         'tokenizer.json': b'{"invented":"never encoded"}',
                         'model_quint8_avx2.onnx': b'invented model; never executed'}
        for name, raw in self.contents.items():
            (self.assets / name).write_bytes(raw)
        self.manifest_raw = ''.join(f'{hashlib.sha256(raw).hexdigest()}  {name}\n'
                                    for name, raw in self.contents.items()).encode()
        self.manifest_path = self.root / 'manifest.sha256'
        self.manifest_path.write_bytes(self.manifest_raw)
        self.lock_raw = (Path(__file__).resolve().parents[1] / 'tooling/nli-runtime-candidate.lock').read_bytes()
        self.tree = load_probe.runtime_probe.inventory(self.installed)
        self.events = []
        self.cgroup = self.root / 'cgroup'
        self.cgroup.mkdir()
        for name, text in {'memory.max': '1073741824\n', 'memory.swap.max': '0\n',
                           'cpu.max': '100000 100000\n', 'pids.max': '64\n',
                           'memory.peak': '201326592\n', 'memory.current': '167772160\n',
                           'memory.events': 'low 0\nhigh 0\nmax 0\noom 0\noom_kill 0\noom_group_kill 0\n'}.items():
            (self.cgroup / name).write_text(text)
        self.inputs = [SimpleNamespace(name=name, type='tensor(int64)', shape=['batch_size', 'sequence_length'])
                       for name in ('input_ids', 'attention_mask', 'token_type_ids')]
        self.outputs = [SimpleNamespace(name='logits', type='tensor(float)', shape=['batch_size', 3])]
        self.providers = ['CPUExecutionProvider']
        self.options = None
        self.ort = SimpleNamespace(GraphOptimizationLevel=SimpleNamespace(ORT_DISABLE_ALL=object()),
                                   ExecutionMode=SimpleNamespace(ORT_SEQUENTIAL=object()),
                                   SessionOptions=FakeOptions, InferenceSession=self.session)
        self.tokenizers = SimpleNamespace(Tokenizer=SimpleNamespace(from_file=self.tokenizer))
        patchers = [patch.object(load_probe.asset_verifier, 'ASSET_MANIFEST', self.manifest_path),
                    patch.object(load_probe, 'ASSET_SIZES', {name: len(raw) for name, raw in self.contents.items()}),
                    patch.object(load_probe, 'CGROUP_ROOT', self.cgroup),
                    patch.object(load_probe, '_boundary_flags', return_value=dict.fromkeys(load_probe.FLAGS, True)),
                    patch.object(load_probe.runtime_probe, 'probe', side_effect=self.imports),
                    patch.object(load_probe.importlib, 'import_module', side_effect=self.import_module),
                    patch.object(load_probe.resource, 'getrusage', return_value=SimpleNamespace(ru_maxrss=131072)),
                    patch.object(load_probe.time, 'monotonic_ns', side_effect=[1000, 5000])]
        for patcher in patchers:
            patcher.start()
            self.addCleanup(patcher.stop)

    def imports(self, root, raw):
        self.events.append('imports')
        self.assertEqual(root, self.installed)
        self.assertEqual(raw, self.lock_raw)
        pins = load_probe.runtime_probe.parse_lock(raw)
        return {'schema_version': 1, 'lock_sha256': hashlib.sha256(raw).hexdigest(), 'tree': self.tree,
                'distribution_count': 24, 'core_versions': {name: pins[name] for name in load_probe.runtime_probe.CORE},
                'flags': dict.fromkeys(load_probe.runtime_probe.FLAGS, True), 'model_executed': False,
                'production_runtime_qualified': False, 'write_authorized': False}

    def import_module(self, name):
        self.events.append('module:' + name)
        if name == 'onnxruntime':
            return self.ort
        if name == 'tokenizers':
            return self.tokenizers
        raise AssertionError('unexpected runtime import')

    def session(self, path, *, sess_options, providers):
        self.events.append('session')
        self.assertEqual(Path(path), self.assets / 'model_quint8_avx2.onnx')
        self.assertEqual(providers, ['CPUExecutionProvider'])
        self.options = sess_options
        self.assertIs(sess_options.graph_optimization_level, self.ort.GraphOptimizationLevel.ORT_DISABLE_ALL)
        self.assertIs(sess_options.execution_mode, self.ort.ExecutionMode.ORT_SEQUENTIAL)
        self.assertEqual(sess_options.intra_op_num_threads, 1)
        self.assertEqual(sess_options.inter_op_num_threads, 1)
        self.assertEqual(sess_options.optimized_model_filepath, '')
        return SimpleNamespace(get_inputs=lambda: self.inputs, get_outputs=lambda: self.outputs,
                               get_providers=lambda: self.providers,
                               run=lambda *_: (_ for _ in ()).throw(AssertionError('inference forbidden')))

    def tokenizer(self, path):
        self.events.append('tokenizer')
        self.assertEqual(Path(path), self.assets / 'tokenizer.json')
        return FakeTokenizer()

    def probe(self):
        return load_probe.probe(self.installed, self.assets, self.lock_raw, self.manifest_raw)

    def verify(self, value):
        return load_probe.verify_report(value, self.lock_raw, self.manifest_raw, self.tree)

    def test_exact_assets_are_verified_before_import_and_load_without_inference(self):
        original = load_probe.asset_verifier.verify_assets

        def verified(path):
            self.events.append('assets_verified')
            return original(path)

        with patch.object(load_probe.asset_verifier, 'verify_assets', side_effect=verified):
            report = self.probe()
        self.assertEqual(self.events, ['assets_verified', 'imports', 'module:onnxruntime',
                                      'module:tokenizers', 'session', 'tokenizer'])
        self.assertTrue(self.verify(report))
        self.assertTrue(report['load_only_qualified'])
        self.assertIs(report['model_loaded'], True)
        self.assertIs(report['tokenizer_loaded'], True)
        self.assertFalse(report['inference_executed'])
        self.assertFalse(report['licence_approved'])
        self.assertFalse(report['production_runtime_qualified'])
        self.assertTrue(all(value is False for value in report['authority'].values()))
        self.assertEqual(report['metrics'], {'load_duration_ns': 4000, 'ru_maxrss_kib': 131072})
        self.assertEqual(report['cgroup']['memory_peak_bytes'], 201326592)
        self.assertEqual(report['cgroup']['memory_current_bytes'], 167772160)

    def test_two_documented_input_variants_are_recorded_without_guessing_optional_input(self):
        self.inputs.pop()
        report = self.probe()
        self.assertEqual([item['name'] for item in report['interface']['inputs']], ['input_ids', 'attention_mask'])
        self.assertTrue(self.verify(report))

    def test_swapped_or_truncated_assets_prevent_every_runtime_import_and_load(self):
        for name in self.contents:
            with self.subTest(name=name):
                original = self.contents[name]
                (self.assets / name).write_bytes(b'x' * len(original))
                with self.assertRaises(load_probe.LoadProbeError):
                    self.probe()
                self.assertEqual(self.events, [])
                (self.assets / name).write_bytes(original[:-1])
                with self.assertRaises(load_probe.LoadProbeError):
                    self.probe()
                self.assertEqual(self.events, [])
                (self.assets / name).write_bytes(original)

    def test_missing_extra_or_symlink_assets_prevent_loading(self):
        target = self.assets / 'tokenizer.json'
        target.unlink()
        with self.assertRaises(load_probe.LoadProbeError):
            self.probe()
        target.symlink_to(self.manifest_path)
        with self.assertRaises(load_probe.LoadProbeError):
            self.probe()
        target.unlink()
        target.write_bytes(self.contents['tokenizer.json'])
        (self.assets / 'unexpected.py').write_text('raise AssertionError("never import")')
        with self.assertRaises(load_probe.LoadProbeError):
            self.probe()
        self.assertEqual(self.events, [])

    def test_manifest_substitution_prevents_loading_even_when_names_are_valid(self):
        self.manifest_raw = self.manifest_raw.replace(self.manifest_raw[:64], b'b' * 64, 1)
        with self.assertRaises(load_probe.LoadProbeError):
            self.probe()
        self.assertEqual(self.events, [])

    def test_process_boundary_and_resource_limits_are_checked_before_runtime_parsing(self):
        for key in load_probe.FLAGS:
            with self.subTest(flag=key):
                flags = dict.fromkeys(load_probe.FLAGS, True)
                flags[key] = False
                with patch.object(load_probe, '_boundary_flags', return_value=flags):
                    with self.assertRaises(load_probe.LoadProbeError):
                        self.probe()
                self.assertEqual(self.events, [])
        for name, bad in (('memory.max', 'max'), ('memory.swap.max', '1'), ('cpu.max', '200000 100000'),
                          ('pids.max', '65'), ('memory.events', 'oom 1\noom_kill 0\noom_group_kill 0\n')):
            with self.subTest(name=name):
                path = self.cgroup / name
                original = path.read_bytes()
                path.write_text(bad)
                with self.assertRaises(load_probe.LoadProbeError):
                    self.probe()
                self.assertEqual(self.events, [])
                path.write_bytes(original)

    def test_import_probe_must_itself_qualify_before_model_loading(self):
        report = self.imports(self.installed, self.lock_raw)
        self.events.clear()
        report['flags']['core_origin_verified'] = False
        with patch.object(load_probe.runtime_probe, 'probe', return_value=report):
            with self.assertRaises(load_probe.LoadProbeError):
                self.probe()
        self.assertEqual(self.events, [])

    def test_wrong_inputs_types_or_output_class_count_hold(self):
        for change in ('extra_input', 'missing_mask', 'float_input', 'wrong_output', 'two_labels', 'bad_rank'):
            with self.subTest(change=change):
                inputs, outputs = copy.deepcopy(self.inputs), copy.deepcopy(self.outputs)
                if change == 'extra_input':
                    self.inputs.append(SimpleNamespace(name='unreviewed', type='tensor(int64)', shape=[1, 2]))
                elif change == 'missing_mask':
                    self.inputs.pop(1)
                elif change == 'float_input':
                    self.inputs[0].type = 'tensor(float)'
                elif change == 'wrong_output':
                    self.outputs[0].name = 'embeddings'
                elif change == 'two_labels':
                    self.outputs[0].shape[-1] = 2
                else:
                    self.inputs[0].shape = [1, 2, 3]
                with patch.object(load_probe.time, 'monotonic_ns', side_effect=[1000, 5000]):
                    with self.assertRaises(load_probe.LoadProbeError):
                        self.probe()
                self.inputs, self.outputs = inputs, outputs

    def test_non_cpu_execution_provider_cannot_pass(self):
        self.providers = ['CUDAExecutionProvider', 'CPUExecutionProvider']
        with self.assertRaises(load_probe.LoadProbeError):
            self.probe()

    def test_oom_events_after_loading_are_a_failure(self):
        original = self.tokenizers.Tokenizer.from_file

        def loaded(path):
            value = original(path)
            (self.cgroup / 'memory.events').write_text('oom 0\noom_kill 1\noom_group_kill 0\n')
            return value

        self.tokenizers.Tokenizer.from_file = loaded
        with self.assertRaises(load_probe.LoadProbeError):
            self.probe()

    def test_host_verifier_rejects_forged_limits_metrics_false_flags_and_extra_fields(self):
        report = self.probe()
        changes = [lambda r: r.update(extra='unreviewed'), lambda r: r.update(inference_executed=0),
                   lambda r: r.update(load_only_qualified=1),
                   lambda r: r.update(model_loaded=False), lambda r: r.update(model_loaded=1),
                   lambda r: r.update(tokenizer_loaded=False), lambda r: r.update(tokenizer_loaded=1),
                   lambda r: r['options'].update(graph_optimization='ORT_ENABLE_ALL'),
                   lambda r: r['options'].update(custom_ops_registered=True),
                   lambda r: r['options'].update(optimized_model_written=True),
                   lambda r: r['options'].update(intra_op_threads=2),
                   lambda r: r['metrics'].update(ru_maxrss_kib=True),
                   lambda r: r['metrics'].update(load_duration_ns=0),
                   lambda r: r['cgroup'].update(memory_max_bytes=2**31),
                   lambda r: r['cgroup']['memory_events'].update(oom=1),
                   lambda r: r['authority'].update(inference_authorized=True),
                   lambda r: r['flags'].update(assets_readonly=1),
                   lambda r: r['import_probe']['tree'].update(sha256='b' * 64)]
        for change in changes:
            altered = copy.deepcopy(report)
            change(altered)
            with self.subTest(report=altered), self.assertRaises(load_probe.LoadProbeError):
                self.verify(altered)

    def test_json_decoder_rejects_duplicates_nonfinite_overflow_and_oversize(self):
        for raw in (b'{"x":1,"x":2}', b'{"x":NaN}', b'{"x":1e999}', b' ' * (load_probe.MAX_REPORT + 1)):
            with self.subTest(raw=raw[:50]), self.assertRaises(load_probe.LoadProbeError):
                load_probe.decode_report(raw)
        report = self.probe()
        self.assertTrue(self.verify(json.dumps(report).encode()))

    def test_runtime_exceptions_and_native_output_are_redacted_by_cli(self):
        def bad_session(*_args, **_kwargs):
            print('private package-controlled output')
            os.write(2, b'private native stderr\n')
            raise RuntimeError('private model path and diagnostic')

        self.ort.InferenceSession = bad_session
        lock = self.root / 'candidate.lock'
        lock.write_bytes(self.lock_raw)
        output = io.StringIO()
        with redirect_stdout(output):
            status = load_probe.main(['probe', '--root', str(self.installed), '--assets', str(self.assets),
                                      '--lock', str(lock), '--manifest', str(self.manifest_path)])
        self.assertEqual(status, 2)
        report = json.loads(output.getvalue())
        self.assertFalse(report['load_only_qualified'])
        self.assertIs(report['model_loaded'], False)
        self.assertIs(report['tokenizer_loaded'], False)
        self.assertFalse(report['inference_executed'])
        self.assertTrue(all(value is False for value in report['authority'].values()))
        self.assertNotIn('private', output.getvalue())


class LoadProbeOriginalContractTests(unittest.TestCase):
    def test_exact_original_asset_sizes_and_model_identity_remain_pinned(self):
        self.assertEqual(load_probe.ASSET_SIZES, {'config.json': 993, 'tokenizer.json': 3558900,
                                                 'model_quint8_avx2.onnx': 82823063})
        self.assertEqual(load_probe.MODEL_ID, 'cross-encoder/nli-MiniLM2-L6-H768')
        self.assertEqual(load_probe.MODEL_REVISION, 'c847a3c0e1cad93a5343183ef183f3044e3fc7c2')

    def test_isolated_cli_bootstraps_only_reviewed_local_dependencies_and_fails_closed(self):
        script = Path(load_probe.__file__).resolve()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            result = subprocess.run([sys.executable, '-I', '-S', '-B', str(script), 'probe',
                                     '--root', str(root / 'installed'), '--assets', str(root / 'assets'),
                                     '--lock', str(root / 'absent.lock'),
                                     '--manifest', str(root / 'absent.sha256')],
                                    capture_output=True, timeout=5, check=False)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stderr, b'')
        report = json.loads(result.stdout)
        self.assertEqual(report['reason'], 'load_unqualified')
        self.assertIs(report['load_only_qualified'], False)
        self.assertIs(report['inference_executed'], False)
        self.assertNotIn(directory.encode(), result.stdout)


class LoadProbeBoundaryTests(unittest.TestCase):
    def setUp(self):
        self.status = (b'Name:\tpython\nCapEff:\t0000000000000000\nCapPrm:\t0000000000000000\n'
                       b'CapBnd:\t0000000000000000\nCapAmb:\t0000000000000000\n'
                       b'NoNewPrivs:\t1\nSeccomp:\t2\n')
        self.group = b'0::/\n'
        # This fixture represents a Linux container, including its mount flags.
        self.linux = SimpleNamespace(ST_RDONLY=1, ST_NOSUID=2, ST_NODEV=4, ST_NOEXEC=8,
                                     statvfs=lambda p: SimpleNamespace(f_flag=self.mounts[str(p)]),
                                     getpid=lambda: self.pid)
        self.mounts = {'/assets': self.linux.ST_RDONLY,
                       '/tmp': self.linux.ST_NOEXEC | self.linux.ST_NOSUID | self.linux.ST_NODEV}
        self.pid = 1

    def observe(self):
        def read(path, _limit):
            return {'/proc/self/status': self.status, '/proc/self/cgroup': self.group}[str(path)]

        with patch.object(load_probe, '_read', side_effect=read), \
                patch.object(load_probe, 'os', self.linux):
            return load_probe._boundary_flags(Path('/assets'))

    def test_observed_mount_proc_and_namespace_controls_must_all_be_present(self):
        self.assertEqual(self.observe(), dict.fromkeys(load_probe.FLAGS, True))
        for original, replacement, flag in (
                (b'CapEff:\t0000000000000000', b'CapEff:\t0000000000000001', 'no_capabilities'),
                (b'CapBnd:\t0000000000000000', b'CapBnd:\t0000000000000001', 'no_capabilities'),
                (b'NoNewPrivs:\t1', b'NoNewPrivs:\t0', 'no_new_privileges'),
                (b'Seccomp:\t2', b'Seccomp:\t0', 'seccomp')):
            with self.subTest(flag=flag, original=original):
                status = self.status
                self.status = status.replace(original, replacement)
                self.assertIs(self.observe()[flag], False)
                self.status = status
        self.group = b'0::/host-sibling\n'
        self.assertIs(self.observe()['cgroup_namespace_root'], False)
        self.pid = 42
        self.assertIs(self.observe()['pid_namespace_init'], False)

    def test_writable_assets_or_missing_scratch_restrictions_are_observed(self):
        self.mounts['/assets'] = 0
        self.assertIs(self.observe()['assets_readonly'], False)
        original = self.mounts['/tmp']
        for removed in (self.linux.ST_NOEXEC, self.linux.ST_NOSUID, self.linux.ST_NODEV):
            self.mounts['/tmp'] = original & ~removed
            self.assertIs(self.observe()['scratch_writable_noexec_nosuid_nodev'], False)
        self.mounts['/tmp'] = original | self.linux.ST_RDONLY
        self.assertIs(self.observe()['scratch_writable_noexec_nosuid_nodev'], False)


if __name__ == '__main__':
    unittest.main()
