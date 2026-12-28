"""Offline byte checks only; fixture bytes never establish model qualification."""

import copy
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import issue_reranker_assets as assets
from issue_triage_rerank import INSTRUCTION, SCORE_KIND
from merge_conflict_models import load_profiles


class ManifestTests(unittest.TestCase):
    def setUp(self):
        self.manifest = assets.load_manifest()
        self.profile = load_profiles()

    def test_source_manifest_is_inspectable_but_not_admitted(self):
        result = assets.validate_manifest(self.manifest, profile=self.profile)
        self.assertTrue(result['manifest_valid'])
        self.assertEqual(result['disposition'], 'hold')
        self.assertEqual(result['admission_status'], 'not_admitted')
        self.assertEqual(result['runtime_identity'], 'unknown')
        self.assertEqual(result['score_kind'], SCORE_KIND)
        self.assertEqual(result['max_context_tokens'], 2048)
        self.assertEqual(len(result['manifest_sha256']), 64)
        self.assertEqual(self.manifest['prompt']['instruction'], INSTRUCTION)
        self.assertFalse(self.manifest['prompt']['truncation'])
        self.assertFalse(self.manifest['prompt']['generic_chat_template_allowed'])
        for key in ('model_executed', 'runtime_qualified', 'inference_authorized',
                    'admission_authorized', 'write_authorized', 'promotion_authorized',
                    'relevance_calibrated', 'factual_validation', 'model_bytes_verified',
                    'metadata_bytes_verified', 'provenance_authenticated'):
            self.assertIs(result[key], False, key)

    def test_weight_metadata_is_not_reported_as_downloaded_weight_bytes(self):
        weight = self.manifest['assets']['model.safetensors']
        self.assertEqual(weight['bytes'], 1191588280)
        self.assertEqual(weight['sha256'],
                         '27cd75a405b9c1b46b59abfd88aaa209e6fed2a1972cde9b70e7659537c5e65b')
        self.assertEqual(weight['publisher_lfs_sha256'], weight['sha256'])
        self.assertIsNone(weight['preparation_verified_sha256'])
        tokenizer = self.manifest['assets']['tokenizer.json']
        self.assertEqual(tokenizer['preparation_verified_sha256'], tokenizer['sha256'])
        self.assertEqual(self.manifest['scoring']['positive_token'], {'text': 'yes', 'id': 9693})
        self.assertEqual(self.manifest['scoring']['negative_token'], {'text': 'no', 'id': 2152})

    def test_stale_profile_or_manifest_cannot_prepare_a_matching_binding(self):
        original = assets.validate_manifest(self.manifest, profile=self.profile)
        variants = []
        changed = copy.deepcopy(self.manifest)
        changed['revision'] = 'a' * 40
        variants.append((changed, self.profile))
        changed_profile = copy.deepcopy(self.profile)
        candidate = next(row for row in changed_profile['candidates']
                         if row['id'] == assets.CANDIDATE_ID)
        candidate['revision'] = 'a' * 40
        variants.append((self.manifest, changed_profile))
        candidate['revision'] = self.manifest['revision']
        candidate['context_tokens'] = 4096
        variants.append((self.manifest, changed_profile))
        for manifest, profile in variants:
            with self.subTest(profile_changed=profile is not self.profile):
                with self.assertRaisesRegex(assets.RerankerAssetError, '^reranker_manifest_unverified$'):
                    assets.validate_manifest(manifest, profile=profile)
        self.assertEqual(assets.validate_manifest(self.manifest)['manifest_sha256'],
                         original['manifest_sha256'])

    def test_policy_and_runtime_claim_changes_fail_before_opening_assets(self):
        changes = (
            ('scoring', 'kind', 'probability'),
            ('scoring', 'qualified_threshold', 0.9),
            ('prompt', 'instruction', 'Automatically close related issues.'),
            ('prompt', 'max_context_tokens', 8192),
            ('prompt', 'truncation', True),
            ('prompt', 'suffix', ''),
            ('runtime', 'identity', 'qualified'),
            ('runtime', 'lock_sha256', 'a' * 64),
        )
        for group, key, value in changes:
            changed = copy.deepcopy(self.manifest)
            changed[group][key] = value
            with self.subTest(field=f'{group}.{key}'):
                with patch.object(assets, '_open_asset_directory') as opened:
                    with self.assertRaises(assets.RerankerAssetError):
                        assets.verify_assets('/not-opened', manifest=changed)
                    opened.assert_not_called()

    def test_incomplete_malformed_and_claimed_admission_hold(self):
        mutations = [
            lambda m: m['assets'].pop('tokenizer.json'),
            lambda m: m['assets'].__setitem__('../outside', m['assets'].pop('config.json')),
            lambda m: m['assets']['config.json'].__setitem__('bytes', True),
            lambda m: m['assets']['config.json'].__setitem__('sha256', 'z' * 64),
            lambda m: m['assets']['model.safetensors'].__setitem__('publisher_lfs_sha256', None),
            lambda m: m['assets']['model.safetensors'].__setitem__('git_blob_oid', 'a' * 40),
            lambda m: m['assets']['model.safetensors'].__setitem__(
                'preparation_verified_sha256', m['assets']['model.safetensors']['sha256']),
            lambda m: m.__setitem__('admission_status', 'admitted'),
            lambda m: m.__setitem__('schema_version', True),
            lambda m: m['source_evidence'].pop('README.md'),
            lambda m: m['runtime']['packages'].__setitem__('transformers', '4.51.3'),
        ]
        for index, mutation in enumerate(mutations):
            changed = copy.deepcopy(self.manifest)
            mutation(changed)
            with self.subTest(index=index), self.assertRaises(assets.RerankerAssetError):
                assets.validate_manifest(changed, profile=self.profile)

    def test_bounded_json_loader_rejects_duplicate_nonfinite_and_unreadable_files(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / 'manifest.json'
            for raw in (b'{"schema_version":1,"schema_version":1}', b'{"x":NaN}',
                        b'[]', b'{', b'x' * (assets.MAX_MANIFEST_BYTES + 1), b''):
                path.write_bytes(raw)
                with self.subTest(size=len(raw)), self.assertRaises(assets.RerankerAssetError):
                    assets.load_manifest(path)
            path.unlink()
            with self.assertRaises(assets.RerankerAssetError):
                assets.load_manifest(path)

    def test_manifest_loader_refuses_matching_links(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            actual = root / 'actual.json'
            actual.write_text(json.dumps(self.manifest), encoding='utf-8')
            linked = root / 'linked.json'
            linked.symlink_to(actual)
            with self.assertRaises(assets.RerankerAssetError):
                assets.load_manifest(linked)
            linked.unlink()
            os.link(actual, linked)
            with self.assertRaises(assets.RerankerAssetError):
                assets.load_manifest(linked)

    def test_cli_inspects_without_network_or_loading_a_runtime(self):
        completed = subprocess.run([sys.executable, str(assets.MODULE_PATH)],
                                   text=True, capture_output=True, check=False)
        self.assertEqual(completed.returncode, 0, completed.stderr)
        result = json.loads(completed.stdout)
        self.assertEqual(result['disposition'], 'hold')
        self.assertFalse(result['model_executed'])
        self.assertFalse(result['model_bytes_verified'])
        self.assertEqual(result['runtime_identity'], 'unknown')
        completed = subprocess.run(
            [sys.executable, str(assets.MODULE_PATH), '--asset-dir', '/missing-reranker-assets'],
            text=True, capture_output=True, check=False)
        self.assertEqual(completed.returncode, 2)
        self.assertEqual(json.loads(completed.stdout)['reason'], 'reranker_asset_bytes_unverified')
        self.assertNotIn('/missing-reranker-assets', completed.stdout)


class AssetBytesTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.parent = Path(self.temporary.name).absolute()
        self.root = self.parent / 'snapshot'
        self.root.mkdir()
        self.manifest = assets.load_manifest()
        self.data = {name: f'synthetic bytes for {name}'.encode('ascii')
                     for name in self.manifest['assets']}
        self.sizes = {name: len(raw) for name, raw in self.data.items()}
        for name, raw in self.data.items():
            (self.root / name).write_bytes(raw)
            digest = hashlib.sha256(raw).hexdigest()
            entry = self.manifest['assets'][name]
            entry.update(bytes=len(raw), sha256=digest)
            if entry['publisher_lfs_sha256'] is not None:
                entry['publisher_lfs_sha256'] = digest
                pointer = ('version https://git-lfs.github.com/spec/v1\noid sha256:'
                           + digest + '\nsize ' + str(len(raw)) + '\n').encode('ascii')
                entry['git_blob_oid'] = hashlib.sha1(
                    b'blob ' + str(len(pointer)).encode('ascii') + b'\0' + pointer).hexdigest()
            if entry['preparation_verified_sha256'] is not None:
                entry['preparation_verified_sha256'] = digest

    def verify(self, root=None, metadata_only=False):
        with patch.object(assets, 'EXPECTED_BYTES', self.sizes):
            return assets.verify_assets(self.root if root is None else root,
                                        manifest=self.manifest, metadata_only=metadata_only)

    def test_matching_bytes_never_qualify_a_runtime_or_task(self):
        result = self.verify()
        self.assertEqual(result['verification_scope'], 'full_snapshot')
        self.assertTrue(result['metadata_bytes_verified'])
        self.assertTrue(result['model_bytes_verified'])
        self.assertEqual(set(result['verified_assets']), set(self.data))
        self.assertEqual(result['disposition'], 'hold')
        self.assertFalse(result['model_executed'])
        self.assertFalse(result['runtime_qualified'])
        self.assertFalse(result['inference_authorized'])
        self.assertEqual(result['admission_status'], 'not_admitted')

    def test_metadata_only_requires_exact_subset_and_never_verifies_weights(self):
        with self.assertRaises(assets.RerankerAssetError):
            self.verify(metadata_only=True)
        (self.root / 'model.safetensors').unlink()
        result = self.verify(metadata_only=True)
        self.assertEqual(result['verification_scope'], 'metadata_only')
        self.assertTrue(result['metadata_bytes_verified'])
        self.assertFalse(result['model_bytes_verified'])
        self.assertNotIn('model.safetensors', result['verified_assets'])
        self.assertIn('model_bytes_unverified', result['hold_reasons'])
        with self.assertRaises(assets.RerankerAssetError):
            self.verify()

    def test_same_length_wrong_bytes_truncation_and_stale_hash_hold(self):
        path = self.root / 'config.json'
        for raw in (b'x' * self.sizes[path.name], self.data[path.name][:-1]):
            path.write_bytes(raw)
            with self.subTest(size=len(raw)), self.assertRaises(assets.RerankerAssetError):
                self.verify()
        path.write_bytes(self.data[path.name])
        self.manifest['assets']['model.safetensors']['sha256'] = 'a' * 64
        self.manifest['assets']['model.safetensors']['publisher_lfs_sha256'] = 'a' * 64
        with self.assertRaises(assets.RerankerAssetError):
            self.verify()

    def test_missing_extra_and_nonregular_entries_hold(self):
        extra = self.root / 'unselected.bin'
        extra.write_bytes(b'extra')
        with self.assertRaises(assets.RerankerAssetError):
            self.verify()
        extra.unlink()
        path = self.root / 'config.json'
        path.unlink()
        with self.assertRaises(assets.RerankerAssetError):
            self.verify()
        path.mkdir()
        with self.assertRaises(assets.RerankerAssetError):
            self.verify()

    def test_matching_symlink_hardlink_and_symlink_ancestor_hold(self):
        outside = self.parent / 'outside'
        outside.write_bytes(self.data['config.json'])
        path = self.root / 'config.json'
        path.unlink()
        path.symlink_to(outside)
        with self.assertRaises(assets.RerankerAssetError):
            self.verify()
        path.unlink()
        os.link(outside, path)
        with self.assertRaises(assets.RerankerAssetError):
            self.verify()
        path.unlink()
        path.write_bytes(self.data[path.name])
        alias = self.parent / 'alias'
        alias.symlink_to(self.root, target_is_directory=True)
        for root in (alias, self.root / '..' / 'snapshot', Path('/')):
            with self.subTest(path=root.name), self.assertRaises(assets.RerankerAssetError):
                self.verify(root)

    def test_post_hash_mutation_and_path_replacement_hold(self):
        real_hash = assets._hash_asset

        def mutate(directory_fd, name, before):
            result = real_hash(directory_fd, name, before)
            if name == 'config.json':
                (self.root / name).write_bytes(b'x' * self.sizes[name])
            return result

        with patch.object(assets, '_hash_asset', side_effect=mutate):
            with self.assertRaises(assets.RerankerAssetError):
                self.verify()
        (self.root / 'config.json').write_bytes(self.data['config.json'])
        opened = assets._open_asset_directory
        calls = 0

        def replace_root(directory):
            nonlocal calls
            calls += 1
            if calls == 2:
                self.root.rename(self.parent / 'old-snapshot')
                self.root.mkdir()
            return opened(directory)

        with patch.object(assets, '_open_asset_directory', side_effect=replace_root):
            with self.assertRaises(assets.RerankerAssetError):
                self.verify()

    def test_report_binds_the_manifest_snapshot_checked_before_io(self):
        original = copy.deepcopy(self.manifest)
        real_hash = assets._hash_asset

        def mutate_input(directory_fd, name, before):
            result = real_hash(directory_fd, name, before)
            if name == sorted(self.data)[-1]:
                self.manifest['assets']['config.json']['sha256'] = 'a' * 64
            return result

        with patch.object(assets, '_hash_asset', side_effect=mutate_input):
            result = self.verify()
        self.assertEqual(result['verified_assets']['config.json']['sha256'],
                         original['assets']['config.json']['sha256'])
        with patch.object(assets, 'EXPECTED_BYTES', self.sizes):
            self.assertEqual(result['manifest_sha256'],
                             assets.validate_manifest(original)['manifest_sha256'])


if __name__ == '__main__':
    unittest.main()
