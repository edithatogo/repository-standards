import hashlib
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from nli_runtime_import_probe import (ProbeError, CORE, FLAGS, parse_lock,
                                      check_distributions, inventory, verify_probe)


class ImportProbeTests(unittest.TestCase):
    def test_exact_historical_lock(self):
        root = Path(__file__).resolve().parents[1]
        raw = (root / 'tooling/nli-runtime-candidate.lock').read_bytes()
        pins = parse_lock(raw)
        self.assertEqual(len(pins), 24)
        self.assertEqual(pins['onnxruntime'], '1.23.2')
        self.assertEqual(pins['numpy'], '2.5.5')
        self.assertEqual(pins['tokenizers'], '0.22.1')

    def test_invalid_or_duplicate_lock_lines_refused(self):
        a = b'foo==1.0 --hash=sha256:' + b'a'*64 + b'\n'
        for raw in (b'', a+a, b'foo>=1.0\n', a.replace(b'foo', b'Foo'), a.replace(b'a'*64, b'g'*64)):
            with self.subTest(raw=raw), self.assertRaises(ProbeError):
                parse_lock(raw)

    def test_exact_installed_distributions_required(self):
        pins = {'foo-bar': '1.0', 'baz': '2.0'}
        self.assertTrue(check_distributions(pins, [('Foo_Bar','1.0'), ('baz','2.0')]))
        for rows in ([('baz','2.0')], [('Foo_Bar','1.0'), ('baz','3.0')],
                     [('Foo_Bar','1.0'), ('baz','2.0'), ('foo-bar','1.0')],
                     [('Foo_Bar','1.0'), ('baz','2.0'), ('extra','1.0')]):
            with self.subTest(rows=rows), self.assertRaises(ProbeError):
                check_distributions(pins, rows)

    def test_tree_digest_includes_paths_and_bytes(self):
        with TemporaryDirectory() as d:
            root = Path(d)
            (root/'a').write_bytes(b'alpha')
            before = inventory(root)
            self.assertEqual(before['files'], 1)
            self.assertEqual(before['bytes'], 5)
            (root/'a').rename(root/'b')
            self.assertNotEqual(before['sha256'], inventory(root)['sha256'])
            (root/'b').write_bytes(b'other')
            self.assertNotEqual(before['sha256'], inventory(root)['sha256'])

    def test_links_and_nonregular_inputs_rejected(self):
        with TemporaryDirectory() as d:
            root = Path(d)
            (root/'a').write_bytes(b'a')
            (root/'link').symlink_to(root/'a')
            with self.assertRaises(ProbeError):
                inventory(root)
            (root/'link').unlink()
            os.link(root/'a', root/'linked')
            with self.assertRaises(ProbeError):
                inventory(root)
            (root/'linked').unlink()
            os.mkfifo(root/'pipe')
            with self.assertRaises(ProbeError):
                inventory(root)

    def test_receipt_requires_exact_flags_and_versions(self):
        raw = (Path(__file__).resolve().parents[1]/'tooling/nli-runtime-candidate.lock').read_bytes()
        pins = parse_lock(raw)
        tree = {'files': 12, 'bytes': 100, 'sha256':'a'*64}
        report = {'schema_version': 1, 'lock_sha256': hashlib.sha256(raw).hexdigest(),
                  'tree': tree, 'distribution_count':24, 'core_versions': {k:pins[k] for k in CORE},
                  'flags': dict.fromkeys(FLAGS, True), 'model_executed':False,
                  'production_runtime_qualified':False, 'write_authorized':False}
        self.assertTrue(verify_probe(report, raw, tree))
        for field in FLAGS:
            with self.subTest(field=field), self.assertRaises(ProbeError):
                verify_probe(dict(report, flags=dict(report['flags'], **{field:False})), raw, tree)
        for change in ({'distribution_count':23}, {'model_executed':True}, {'tree':dict(tree,bytes=101)},
                       {'extra':'raw'}, {'core_versions':dict(report['core_versions'],numpy='unknown')},
                       {'lock_sha256':'b'*64}, {'flags':dict(report['flags'], isolated=1)}):
            with self.subTest(change=change), self.assertRaises(ProbeError):
                verify_probe(dict(report,**change),raw,tree)
