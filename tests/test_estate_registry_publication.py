"""Scope partitions explain enrollment gaps without changing evidence authority."""
from __future__ import annotations

import copy
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

import estate_evidence as e
from estate_registry_reconciliation import classify_registry_reconciliation
import test_estate_evidence as cases
from test_estate_evidence import FakeAPI, NOW, SHA, repository


class RegistryPublicationTests(unittest.TestCase):
    def test_isolated_native_collector_loads_its_reviewed_sibling(self):
        root = Path(__file__).resolve().parents[1]
        result = subprocess.run([sys.executable, '-I', str(root / 'scripts/estate_evidence.py'), '--help'],
                                cwd=tempfile.gettempdir(), capture_output=True, text=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('--private-output', result.stdout)

    def inputs(self, complete=True):
        repos = [
            repository(1, 'owner/registered-public'),
            repository(2, 'owner/private-eligible-marker', private=True),
            repository(3, 'owner/public-fork', fork=True),
            repository(4, 'owner/private-fork-marker', private=True, fork=True),
            repository(5, 'owner/public-archive', archived=True),
            repository(6, 'owner/private-archive-marker', private=True, archived=True),
            repository(7, 'owner/public-disabled', disabled=True),
            repository(8, 'owner/private-disabled-marker', private=True,
                       disabled=True, archived=True, fork=True),
        ]
        registry = [
            {'repository': repos[i - 1]['full_name'], **({'repository_id': i} if i != 4 else {})}
            for i in (1, 4, 5, 7)
        ]
        discovery = {'source': 'authenticated_owned', 'complete': complete,
                     'problems': [] if complete else ['inventory_changed'],
                     'unobservable_owned_total': None, 'repositories': repos}
        reconciliation = e.reconcile(FakeAPI([]), registry, repos, 'owner', NOW)
        reconciliation['scope_classification'] = classify_registry_reconciliation(
            discovery, reconciliation)
        return discovery, reconciliation

    def snapshot(self, complete=True):
        discovery, reconciliation = self.inputs(complete)
        return e.make_snapshot([e.empty_row(repo, NOW) for repo in discovery['repositories']],
                               discovery, reconciliation, NOW, SHA, 123, [])

    def test_public_partition_distinguishes_eligible_unmatched_from_all_unmatched(self):
        snapshot = self.snapshot()
        report = e.public_report(snapshot)
        scope = report['registry_scope']
        self.assertEqual(report['reconciliation']['unregistered'], 4)
        self.assertEqual(scope['by_scope']['active_nonfork']['unregistered'],
                         {'public': 0, 'private': 1})
        self.assertEqual(scope['eligible_total'], 2)
        self.assertEqual(scope['visibility_totals'], {'public': 4, 'private': 4})
        self.assertEqual(scope['identity_binding'], {'stable_id': 3, 'name_or_alias': 1})
        self.assertEqual(report['controls']['exceptions']['unknown'], 8)
        self.assertEqual(report['controls']['enforcement']['pass'], 0)
        self.assertEqual(report['assurance'], 'not_certified')
        e.validate_snapshot(snapshot, NOW)
        e.validate_public(report, NOW, require_complete=True)
        text = json.dumps(report) + e.markdown(report)
        self.assertIn('Active non-fork (historical inventory scope)', text)
        self.assertIn('PR-disabled repositories', text)
        for marker in ('owner/', 'private-eligible-marker', 'private-fork-marker',
                       'private-archive-marker', 'private-disabled-marker'):
            self.assertNotIn(marker, text)

    def test_public_projection_rejects_extra_private_scope_fields(self):
        snapshot = self.snapshot()
        snapshot['reconciliation']['scope_classification']['repository_ids'] = [1, 2]
        with self.assertRaises(e.EvidenceError):
            e.public_report(snapshot)

    def test_private_and_public_schemas_reject_unallowlisted_scope_identity(self):
        snapshot = self.snapshot()
        report = e.public_report(snapshot)
        root = Path(__file__).resolve().parents[1]
        e.schema_check(snapshot, root / 'schemas/estate-evidence.schema.json')
        e.schema_check(report, root / 'schemas/estate-evidence-public.schema.json')
        for candidate, path, scope in (
            (snapshot, 'estate-evidence.schema.json', snapshot['reconciliation']['scope_classification']),
            (report, 'estate-evidence-public.schema.json', report['registry_scope']),
        ):
            scope['private_repository_hashes'] = ['c' * 64]
            with self.assertRaises(e.EvidenceError):
                e.schema_check(candidate, root / 'schemas' / path)

    def test_public_and_private_semantics_bind_all_observed_partition_totals(self):
        changes = (
            ('observed_total', 9), ('eligible_total', 3), ('matched_total', 3),
            ('unregistered_total', 3), ('discovery_complete', False),
            ('known_unavailable', 1), ('duplicate_registry_entries', 1),
        )
        for key, value in changes:
            with self.subTest(key=key):
                snapshot = self.snapshot()
                report = e.public_report(snapshot)
                snapshot['reconciliation']['scope_classification'][key] = value
                report['registry_scope'][key] = value
                with self.assertRaises(e.EvidenceError):
                    e.validate_snapshot(snapshot, NOW)
                with self.assertRaises(e.EvidenceError):
                    e.validate_public(report, NOW)

    def test_partial_discovery_cannot_become_complete_by_classifying_it(self):
        report = e.public_report(self.snapshot(complete=False))
        self.assertFalse(report['inventory_complete_for_declared_scope'])
        self.assertFalse(report['registry_scope']['discovery_complete'])
        e.validate_public(report, NOW)
        with self.assertRaises(e.EvidenceError):
            e.validate_public(report, NOW, require_complete=True)

    def test_internally_consistent_cells_must_match_the_private_witnesses(self):
        snapshot = self.snapshot()
        scope = snapshot['reconciliation']['scope_classification']['by_scope']
        scope['active_nonfork'] = {
            'registered': {'public': 0, 'private': 1},
            'unregistered': {'public': 1, 'private': 0}}
        scope['active_fork'] = {
            'registered': {'public': 1, 'private': 0},
            'unregistered': {'public': 0, 'private': 1}}
        # Every total and scope/visibility margin is unchanged, but the
        # resulting enrollment candidates contradict the captured match map.
        with self.assertRaises(e.EvidenceError):
            e.validate_snapshot(snapshot, NOW)
        with self.assertRaises(e.EvidenceError):
            e.public_report(snapshot)

    def test_binding_witness_is_private_required_unique_and_observed(self):
        for mutation in ('missing', 'duplicate', 'unobserved', 'extra_field', 'changed_binding'):
            with self.subTest(mutation=mutation):
                snapshot = self.snapshot()
                bindings = snapshot['reconciliation']['identity_bindings']
                if mutation == 'missing':
                    del snapshot['reconciliation']['identity_bindings']
                elif mutation == 'duplicate':
                    bindings.append(copy.deepcopy(bindings[0]))
                elif mutation == 'unobserved':
                    bindings[0]['repository_id'] = 99999
                elif mutation == 'extra_field':
                    bindings[0]['private_path'] = 'private-marker'
                else:
                    bindings[0]['binding'] = 'name_or_alias'
                with self.assertRaises(e.EvidenceError):
                    e.public_report(snapshot)
        report = e.public_report(self.snapshot())
        self.assertNotIn('identity_bindings', json.dumps(report))
        self.assertNotIn('repository_id', json.dumps(report))

    def test_historical_v1_receipts_without_partition_remain_readable(self):
        snapshot = cases.PublicationTests().snapshot()
        report = e.public_report(snapshot)
        self.assertNotIn('registry_scope', report)
        e.validate_snapshot(snapshot, NOW)
        e.validate_public(report, NOW)

    def test_drift_binds_scope_classification_without_using_the_observation_clock(self):
        first = self.snapshot()
        second = copy.deepcopy(first)
        second['reconciliation']['scope_classification']['identity_binding'] = {
            'stable_id': 2, 'name_or_alias': 2}
        second['reconciliation']['identity_bindings'][0]['binding'] = 'name_or_alias'
        self.assertNotEqual(e.drift_key(first), e.drift_key(second))
        first['generated_at'] = '2026-11-14T07:00:00+00:00'
        self.assertEqual(e.drift_key(first), e.drift_key(self.snapshot()))

    def test_collector_always_emits_scope_and_binds_classifier_source(self):
        discovery, reconciliation = self.inputs()
        reconciliation.pop('scope_classification')
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            registry = root / 'registry.json'
            registry.write_text('{"repositories": []}', encoding='utf-8')
            output = io.StringIO()
            with patch.dict(os.environ, {'ESTATE_AUDIT_TOKEN': 'fixture-only'}, clear=True), \
                    patch.object(e, 'API'), \
                    patch.object(e, 'discover', return_value=discovery), \
                    patch.object(e, 'reconcile', return_value=reconciliation), \
                    patch.object(e, 'collect_repo', side_effect=lambda api, repo, entry, now: e.empty_row(repo, now)), \
                    redirect_stdout(output):
                result = e.main(['--registry', str(registry), '--private-output', str(root / 'private.json'),
                                 '--public-dir', str(root / 'public'), '--source-sha', SHA,
                                 '--run-id', '123', '--workers', '1'])
            self.assertEqual(result, 0, output.getvalue())
            public = json.loads((root / 'public/estate-evidence.json').read_text())
            self.assertEqual(public['registry_scope']['observed_total'], 8)
            self.assertIn('registry_classifier', public['input_hashes'])
            self.assertNotIn('private-eligible-marker', output.getvalue())


if __name__ == '__main__':
    unittest.main()
