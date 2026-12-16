"""Scope accounting must preserve uncertainty without publishing identities."""
from __future__ import annotations

import copy
import itertools
import json
import unittest

from estate_registry_reconciliation import (
    RegistryReconciliationError,
    classify_registry_reconciliation,
    validate_scope_classification,
)


def repository(number=1, **changes):
    row = dict(id=number, full_name=f'owner/repo-{number}', private=False,
               fork=False, archived=False, disabled=False)
    row.update(changes)
    return row


def inputs(rows=None, entries=None, *, complete=True, unavailable=None, duplicates=0):
    rows = [repository()] if rows is None else rows
    entries = {} if entries is None else entries
    unavailable = [] if unavailable is None else unavailable
    return (
        {'complete': complete, 'repositories': rows},
        {'entries': entries, 'unavailable': unavailable, 'counts': {
            'matched': len(entries), 'unregistered': len(rows) - len(entries),
            'known_unavailable': len(unavailable),
            'duplicate_registry_entries': duplicates,
        }},
    )


def registered(row, *, bound=True, name=None):
    entry = {'repository': row['full_name'] if name is None else name}
    if bound:
        entry['repository_id'] = row['id']
    return entry


def empty_scope():
    return {
        'active_nonfork': {'registered': {'public': 0, 'private': 0},
                           'unregistered': {'public': 0, 'private': 0}},
        'active_fork': {'registered': {'public': 0, 'private': 0},
                        'unregistered': {'public': 0, 'private': 0}},
        'archived': {'registered': {'public': 0, 'private': 0},
                     'unregistered': {'public': 0, 'private': 0}},
        'disabled': {'registered': {'public': 0, 'private': 0},
                     'unregistered': {'public': 0, 'private': 0}},
    }


class ClassificationTests(unittest.TestCase):
    def test_exact_mixed_aggregate(self):
        rows = [repository(1), repository(2, private=True), repository(3, fork=True),
                repository(4, private=True, fork=True, archived=True),
                repository(5, private=True, fork=True, archived=True, disabled=True)]
        entries = {1: registered(rows[0]), 3: registered(rows[2], bound=False),
                   4: registered(rows[3])}
        discovery, reconciliation = inputs(rows, entries, unavailable=[{'private': True}],
                                           duplicates=2)
        expected_scope = empty_scope()
        expected_scope['active_nonfork']['registered']['public'] = 1
        expected_scope['active_nonfork']['unregistered']['private'] = 1
        expected_scope['active_fork']['registered']['public'] = 1
        expected_scope['archived']['registered']['private'] = 1
        expected_scope['disabled']['unregistered']['private'] = 1
        self.assertEqual(classify_registry_reconciliation(discovery, reconciliation), {
            'discovery_complete': True, 'observed_total': 5, 'eligible_total': 2,
            'matched_total': 3, 'unregistered_total': 2,
            'visibility_totals': {'public': 2, 'private': 3},
            'known_unavailable': 1, 'duplicate_registry_entries': 2,
            'by_scope': expected_scope,
            'identity_binding': {'stable_id': 2, 'name_or_alias': 1},
        })

    def test_all_flag_overlaps_have_one_scope_and_partition_every_dimension(self):
        rows, entries = [], {}
        for disabled, archived, fork, private, matched in itertools.product(
                (False, True), repeat=5):
            row = repository(len(rows) + 1, disabled=disabled, archived=archived,
                             fork=fork, private=private)
            rows.append(row)
            if matched:
                entries[row['id']] = registered(row, bound=private)
        result = classify_registry_reconciliation(*inputs(rows, entries))
        self.assertEqual(result['observed_total'], 32)
        self.assertEqual(result['eligible_total'], 4)
        self.assertEqual(result['matched_total'], 16)
        self.assertEqual(result['unregistered_total'], 16)
        self.assertEqual(result['visibility_totals'], {'public': 16, 'private': 16})
        self.assertEqual(result['identity_binding'], {'stable_id': 8, 'name_or_alias': 8})
        for scope, count in [('disabled', 4), ('archived', 2),
                             ('active_fork', 1), ('active_nonfork', 1)]:
            self.assertEqual(result['by_scope'][scope], {
                'registered': {'public': count, 'private': count},
                'unregistered': {'public': count, 'private': count},
            })
        validate_scope_classification(result)

    def test_incomplete_discovery_and_empty_inventory_remain_observations(self):
        for rows in ([], [repository(1, private=True)]):
            result = classify_registry_reconciliation(*inputs(rows, complete=False))
            self.assertIs(result['discovery_complete'], False)
            self.assertEqual(result['observed_total'], len(rows))
            self.assertEqual(result['unregistered_total'], len(rows))
            validate_scope_classification(result, discovery_complete=False)

    def test_order_is_irrelevant_and_inputs_are_not_mutated(self):
        rows = [repository(1), repository(2, private=True), repository(3, archived=True)]
        entries = {1: registered(rows[0]), 3: registered(rows[2], bound=False)}
        discovery, reconciliation = inputs(rows, entries)
        before = copy.deepcopy((discovery, reconciliation))
        result = classify_registry_reconciliation(discovery, reconciliation)
        self.assertEqual((discovery, reconciliation), before)
        reordered = inputs(list(reversed(rows)), dict(reversed(list(entries.items()))))
        self.assertEqual(result, classify_registry_reconciliation(*reordered))

    def test_stable_id_rename_and_resolved_alias_keep_distinct_binding_strengths(self):
        rows = [repository(1, full_name='owner/renamed'), repository(2)]
        entries = {1: registered(rows[0], name='owner/old-name'),
                   2: registered(rows[1], name='owner/resolved-alias', bound=False)}
        result = classify_registry_reconciliation(*inputs(rows, entries))
        self.assertEqual(result['identity_binding'], {'stable_id': 1, 'name_or_alias': 1})

    def test_recreated_repository_already_refused_by_reconcile_stays_unregistered(self):
        row = repository(2, full_name='owner/reused-name')
        unavailable = [{'repository': 'owner/reused-name', 'repository_id': 1,
                        'reason': 'repository_identity_changed', 'state': 'unknown'}]
        result = classify_registry_reconciliation(*inputs([row], unavailable=unavailable))
        self.assertEqual(result['matched_total'], 0)
        self.assertEqual(result['unregistered_total'], 1)
        self.assertEqual(result['known_unavailable'], 1)
        self.assertEqual(result['identity_binding'], {'stable_id': 0, 'name_or_alias': 0})

    def test_recorded_duplicate_registry_diagnostic_is_not_dropped(self):
        result = classify_registry_reconciliation(*inputs(duplicates=3))
        self.assertEqual(result['duplicate_registry_entries'], 3)
        self.assertEqual(result['unregistered_total'], 1)

    def test_duplicate_discovery_identity_or_casefolded_name_is_rejected(self):
        for rows in ([repository(1), repository(1, full_name='owner/other')],
                     [repository(1, full_name='Owner/Name'),
                      repository(2, full_name='owner/name')]):
            with self.subTest(rows=rows), self.assertRaises(RegistryReconciliationError):
                classify_registry_reconciliation(*inputs(rows))

    def test_invalid_or_missing_discovery_fields_are_rejected(self):
        changes = [('id', bad) for bad in (True, False, 0, -1, 1.0, '1', None)]
        changes += [('full_name', bad) for bad in ('', 'name', 'owner/name/extra', None)]
        changes += [(flag, bad) for flag in ('private', 'fork', 'archived', 'disabled')
                    for bad in (0, 1, 'false', None)]
        for key, value in changes:
            with self.subTest(key=key, value=value), self.assertRaises(RegistryReconciliationError):
                classify_registry_reconciliation(*inputs([repository(**{key: value})]))
        for key in ('id', 'full_name', 'private', 'fork', 'archived', 'disabled'):
            row = repository()
            del row[key]
            with self.subTest(missing=key), self.assertRaises(RegistryReconciliationError):
                classify_registry_reconciliation(*inputs([row]))

    def test_completeness_and_input_containers_are_strict(self):
        for complete in (0, 1, 'true', None):
            with self.subTest(complete=complete), self.assertRaises(RegistryReconciliationError):
                classify_registry_reconciliation(*inputs(complete=complete))
        for discovery, reconciliation in ((None, {}), ({}, {}),
                ({'complete': True, 'repositories': {}}, {}),
                ({'complete': True, 'repositories': [None]}, {}),
                (inputs()[0], {'entries': [], 'counts': {}})):
            with self.subTest(discovery=discovery), self.assertRaises(RegistryReconciliationError):
                classify_registry_reconciliation(discovery, reconciliation)

    def test_invalid_matched_keys_and_conflicting_present_ids_are_rejected(self):
        row = repository()
        for key in (True, 0, -1, 1.0, '1', None, 2):
            with self.subTest(key=key), self.assertRaises(RegistryReconciliationError):
                classify_registry_reconciliation(*inputs([row], {key: registered(row)}))
        for repo_id in (True, False, 0, -1, '1', 1.0, None, 2):
            entry = registered(row)
            entry['repository_id'] = repo_id
            with self.subTest(repo_id=repo_id), self.assertRaises(RegistryReconciliationError):
                classify_registry_reconciliation(*inputs([row], {1: entry}))

    def test_invalid_duplicate_or_contradictory_matched_names_are_rejected(self):
        row = repository()
        for entry in (None, [], {}, {'repository': None}, {'repository': 'invalid'}):
            with self.subTest(entry=entry), self.assertRaises(RegistryReconciliationError):
                classify_registry_reconciliation(*inputs([row], {1: entry}))
        rows = [repository(1), repository(2)]
        entries = {1: registered(rows[0], name='Owner/Duplicate'),
                   2: registered(rows[1], name='owner/duplicate')}
        with self.assertRaises(RegistryReconciliationError):
            classify_registry_reconciliation(*inputs(rows, entries))
        entries = {1: registered(rows[0], name=rows[1]['full_name'], bound=False)}
        with self.assertRaises(RegistryReconciliationError):
            classify_registry_reconciliation(*inputs(rows, entries))

    def test_invalid_reconciliation_counts_or_unavailable_partition_are_rejected(self):
        for key in ('matched', 'unregistered', 'known_unavailable', 'duplicate_registry_entries'):
            for bad in (True, -1, 0.0, '0', None):
                discovery, reconciliation = inputs()
                reconciliation['counts'][key] = bad
                with self.subTest(key=key, bad=bad), self.assertRaises(RegistryReconciliationError):
                    classify_registry_reconciliation(discovery, reconciliation)
        for key in ('matched', 'unregistered', 'known_unavailable'):
            discovery, reconciliation = inputs()
            reconciliation['counts'][key] += 1
            with self.subTest(key=key), self.assertRaises(RegistryReconciliationError):
                classify_registry_reconciliation(discovery, reconciliation)
        discovery, reconciliation = inputs()
        reconciliation['unavailable'] = {}
        with self.assertRaises(RegistryReconciliationError):
            classify_registry_reconciliation(discovery, reconciliation)

    def test_private_names_ids_and_unrelated_fields_never_leave_classifier(self):
        private_name = 'private-owner/unique-private-project-marker'
        private_id = 987654321012345
        row = repository(private_id, full_name=private_name, private=True)
        row['description'] = 'SYNTHETIC_SECRET_MARKER'
        entry = registered(row)
        entry['private_notes'] = 'SYNTHETIC_REGISTRY_MARKER'
        discovery, reconciliation = inputs([row], {private_id: entry},
                                           unavailable=[{'repository': 'hidden/missing'}])
        rendered = json.dumps(classify_registry_reconciliation(discovery, reconciliation))
        for forbidden in (private_name, str(private_id), 'SYNTHETIC_SECRET_MARKER',
                          'SYNTHETIC_REGISTRY_MARKER', 'hidden/missing',
                          'certified', 'enroll', 'approved', 'action'):
            self.assertNotIn(forbidden, rendered)
        entry['repository_id'] = private_id + 1
        with self.assertRaises(RegistryReconciliationError) as error:
            classify_registry_reconciliation(discovery, reconciliation)
        self.assertIsInstance(error.exception, ValueError)
        self.assertEqual(str(error.exception), 'conflicting_registry_identity')


class AggregateValidationTests(unittest.TestCase):
    def setUp(self):
        rows = [repository(1), repository(2, private=True), repository(3, fork=True)]
        self.value = classify_registry_reconciliation(*inputs(
            rows, {1: registered(rows[0]), 2: registered(rows[1], bound=False)},
            unavailable=[{}], duplicates=2))

    def test_all_external_bindings_accept_matching_values(self):
        self.assertIsNone(validate_scope_classification(
            self.value, observed_total=3, eligible_total=2, matched_total=2,
            unregistered_total=1, private_total=1, discovery_complete=True,
            known_unavailable=1, duplicate_registry_entries=2))

    def test_zero_external_bindings_are_checked_and_empty_counts_are_valid(self):
        bindings = dict(observed_total=0, eligible_total=0, matched_total=0,
                        unregistered_total=0, private_total=0, known_unavailable=0,
                        duplicate_registry_entries=0)
        empty = classify_registry_reconciliation(*inputs([], complete=False))
        self.assertIsNone(validate_scope_classification(empty, discovery_complete=False, **bindings))
        for key in bindings:
            with self.subTest(key=key), self.assertRaises(RegistryReconciliationError):
                validate_scope_classification(self.value, **{key: 0})

    def test_unknown_and_missing_keys_at_every_level_are_rejected(self):
        paths = [(), ('visibility_totals',), ('by_scope',),
                 ('by_scope', 'active_nonfork'),
                 ('by_scope', 'active_nonfork', 'registered'), ('identity_binding',)]
        for path in paths:
            for action in ('add', 'remove'):
                value = copy.deepcopy(self.value)
                target = value
                for key in path:
                    target = target[key]
                if action == 'add':
                    target['private-identity-marker'] = 'hidden/repo'
                else:
                    del target[next(iter(target))]
                with self.subTest(path=path, action=action), self.assertRaises(RegistryReconciliationError):
                    validate_scope_classification(value)

    def test_invalid_count_types_and_negative_counts_are_rejected_everywhere(self):
        paths = [(key,) for key in ('observed_total', 'eligible_total', 'matched_total',
                 'unregistered_total', 'known_unavailable', 'duplicate_registry_entries')]
        paths += [('visibility_totals', 'public'), ('identity_binding', 'stable_id'),
                  ('by_scope', 'active_nonfork', 'registered', 'public')]
        for path in paths:
            for bad in (True, False, -1, 1.0, '1', None):
                value = copy.deepcopy(self.value)
                target = value
                for key in path[:-1]:
                    target = target[key]
                target[path[-1]] = bad
                with self.subTest(path=path, bad=bad), self.assertRaises(RegistryReconciliationError):
                    validate_scope_classification(value)

    def test_each_partition_and_binding_sum_is_checked(self):
        paths = [('observed_total',), ('eligible_total',), ('matched_total',),
                 ('unregistered_total',), ('visibility_totals', 'public'),
                 ('visibility_totals', 'private'), ('identity_binding', 'stable_id'),
                 ('identity_binding', 'name_or_alias'),
                 ('by_scope', 'archived', 'unregistered', 'private')]
        for path in paths:
            value = copy.deepcopy(self.value)
            target = value
            for key in path[:-1]:
                target = target[key]
            target[path[-1]] += 1
            with self.subTest(path=path), self.assertRaises(RegistryReconciliationError):
                validate_scope_classification(value)

    def test_matching_totals_do_not_hide_misallocated_registration_or_visibility(self):
        value = copy.deepcopy(self.value)
        cell = value['by_scope']['active_nonfork']
        cell['registered']['public'] -= 1
        cell['unregistered']['public'] += 1
        with self.assertRaises(RegistryReconciliationError):
            validate_scope_classification(value)
        value = copy.deepcopy(self.value)
        cell = value['by_scope']['active_nonfork']['registered']
        cell['public'] -= 1
        cell['private'] += 1
        with self.assertRaises(RegistryReconciliationError):
            validate_scope_classification(value)

    def test_external_count_bindings_reject_wrong_values_and_types(self):
        bindings = {'observed_total': 3, 'eligible_total': 2, 'matched_total': 2,
                    'unregistered_total': 1, 'private_total': 1, 'known_unavailable': 1,
                    'duplicate_registry_entries': 2}
        for key, correct in bindings.items():
            for bad in (correct + 1, True, False, -1, 1.0, '1'):
                with self.subTest(key=key, bad=bad), self.assertRaises(RegistryReconciliationError):
                    validate_scope_classification(self.value, **{key: bad})

    def test_completeness_is_strict_and_false_external_binding_is_not_ignored(self):
        for bad in (0, 1, 'true', None):
            value = copy.deepcopy(self.value)
            value['discovery_complete'] = bad
            with self.subTest(value=bad), self.assertRaises(RegistryReconciliationError):
                validate_scope_classification(value)
        for expected in (False, 0, 1, 'true'):
            with self.subTest(expected=expected), self.assertRaises(RegistryReconciliationError):
                validate_scope_classification(self.value, discovery_complete=expected)

    def test_non_objects_and_nested_non_objects_have_fixed_private_safe_errors(self):
        for value in (None, [], 1, 'hidden/private-name'):
            with self.subTest(value=value), self.assertRaises(RegistryReconciliationError) as error:
                validate_scope_classification(value)
            self.assertEqual(str(error.exception), 'invalid_scope_shape')
        for key in ('visibility_totals', 'by_scope', 'identity_binding'):
            value = copy.deepcopy(self.value)
            value[key] = ['hidden/private-name']
            with self.subTest(key=key), self.assertRaises(RegistryReconciliationError) as error:
                validate_scope_classification(value)
            self.assertEqual(str(error.exception), 'invalid_scope_shape')


if __name__ == '__main__':
    unittest.main()
