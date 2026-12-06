"""Read-only public issue discovery, stability and bounded candidate ranking."""
import copy
import json
import unittest

from systemone_issue_inventory import (REPOSITORY, REPOSITORY_ID, collect,
                                       project_issue, rank_candidates)

PREFIX = 'repos/' + REPOSITORY
CANONICAL = {'scorecard': 54, 'tooling': 61}
NOW = '2026-12-06T08:00:00Z'


def repo(count=5, **extra):
    return {'id': REPOSITORY_ID, 'full_name': REPOSITORY, 'private': False,
            'archived': False, 'disabled': False, 'default_branch': 'main',
            'open_issues_count': count, **extra}


def row(number, title, body='Reproduction details', **extra):
    return {'id': number + 1000, 'number': number, 'state': 'open',
            'repository_url': 'https://api.github.com/' + PREFIX,
            'url': f'https://api.github.com/{PREFIX}/issues/{number}',
            'updated_at': NOW, 'created_at': NOW, 'title': title, 'body': body,
            **extra}


def fixtures():
    return [row(54, 'Scorecard canonical tracker'), row(61, 'Tooling canonical tracker'),
            row(62, 'Improve parser timeout diagnostics', 'Report A'),
            row(63, 'Improve parser timeout diagnostics', 'Report A'),
            row(64, 'Improve parser timeout diagnostics', pull_request={'url': 'https://example.invalid'})]


class Provider:
    def __init__(self, first=None, second=None, repositories=None):
        self.first = fixtures() if first is None else first
        self.second = self.first if second is None else second
        self.repositories = [repo(len(self.first)), repo(len(self.second)), repo(len(self.second))] if repositories is None else repositories
        self.calls = []
        self.pass_index = -1

    def __call__(self, path, query):
        self.calls.append((path, dict(query)))
        if path == PREFIX:
            self.pass_index += 1
            return copy.deepcopy(self.repositories[self.pass_index])
        if path != PREFIX + '/issues' or query != {'state': 'open', 'sort': 'created', 'direction': 'asc',
                                                  'per_page': 100, 'page': query.get('page')}:
            raise AssertionError('unexpected provider request')
        rows = self.first if self.pass_index == 0 else self.second
        start = (query['page'] - 1) * 100
        return copy.deepcopy(rows[start:start + 100])


class IssueInventoryTests(unittest.TestCase):
    def test_stable_inventory_reports_aggregates_only_and_never_classifies(self):
        provider = Provider()
        result = collect(provider, canonical=CANONICAL)
        self.assertEqual(result['disposition'], 'native_observation_complete')
        self.assertEqual(result['open_items'], 5)
        self.assertEqual(result['open_issues'], 4)
        self.assertEqual(result['open_pull_requests'], 1)
        self.assertEqual(result['canonical_observed'], {'scorecard': True, 'tooling': True})
        self.assertEqual(result['issues_with_candidates'], 2)
        self.assertEqual(result['candidate_links']['exact_content'], 2)
        self.assertEqual(result['eligible_target_issues'], 4)
        self.assertEqual(len(provider.calls), 5)
        self.assertFalse(result['classification_complete'])
        for key in ('write_authorized', 'inference_authorized', 'egress_authorized', 'close_authorized'):
            self.assertIs(result[key], False)
        self.assertEqual(result['model_calls'], 0)
        serialized = json.dumps(result)
        for raw in ('Report A', 'Improve parser', 'Scorecard canonical', '1062'):
            self.assertNotIn(raw, serialized)

    def test_changed_inventory_count_or_content_holds_without_partial_metrics(self):
        original = fixtures()
        changed = copy.deepcopy(original)
        changed[2]['body'] = 'Changed without timestamp change'
        for provider in (Provider(first=original, second=changed),
                         Provider(first=original, second=original[:-1]),
                         Provider(repositories=[repo(5), repo(5), repo(4)])):
            with self.subTest(provider=provider):
                result = collect(provider, canonical=CANONICAL)
                self.assertEqual(result['disposition'], 'hold')
                self.assertIsNone(result['open_issues'])
                self.assertIsNone(result['candidate_links'])
                self.assertFalse(result['inventory_complete'])

    def test_wrong_identity_bad_rows_or_duplicate_items_hold(self):
        for provider in (Provider(repositories=[repo(private=True)]),
                         Provider(repositories=[repo(id=True)]),
                         Provider(first=fixtures() + [fixtures()[0]]),
                         Provider(first=[row(54, 'Tracker', repository_url='https://example.invalid')]),
                         Provider(first=[row(54, 'Tracker', updated_at='2026-99-99T00:00:00Z')]),
                         Provider(first=[row(54, 'Tracker', pull_request=None)])):
            with self.subTest(provider=provider):
                self.assertEqual(collect(provider, canonical=CANONICAL)['disposition'], 'hold')

    def test_complete_pagination_at_exact_page_boundary_and_budget_hold(self):
        rows = [row(i, f'Unique item {i}') for i in range(1, 101)]
        provider = Provider(first=rows, repositories=[repo(100)] * 3)
        result = collect(provider, canonical=CANONICAL)
        self.assertEqual(result['open_issues'], 100)
        self.assertEqual([q['page'] for p, q in provider.calls if p.endswith('/issues')], [1, 2, 1, 2])
        overflow = Provider(repositories=[repo(201)])
        self.assertEqual(collect(overflow, canonical=CANONICAL)['disposition'], 'hold')
        self.assertEqual(len(overflow.calls), 1)

    def test_oversized_inputs_are_retained_as_counts_not_silently_truncated(self):
        rows = [row(54, 'Scorecard', 'x' * 16385), row(61, 'Tooling', 'é' * 2049),
                row(70, 'Small target', None)]
        provider = Provider(first=rows, repositories=[repo(3)] * 3)
        result = collect(provider, canonical=CANONICAL)
        self.assertEqual(result['open_issues'], 3)
        self.assertEqual(result['eligible_target_issues'], 2)
        self.assertEqual(result['oversize_target_issues'], 1)
        self.assertEqual(result['eligible_candidate_issues'], 1)
        self.assertEqual(result['oversize_candidate_issues'], 2)

    def test_ranking_prioritises_exact_content_and_limits_lexical_candidates(self):
        rows = [row(1, 'Improve parser timeout diagnostics', 'A'),
                row(2, 'Improve parser timeout diagnostics', 'B'),
                row(3, 'Improve parser timeout diagnostics', 'A'),
                row(4, 'Improve parser timeout diagnostics details', 'C'),
                row(5, 'Improve parser timeout diagnostics report', 'D'),
                row(6, 'Improve parser timeout diagnostics', 'x' * 4097),
                row(7, 'Improve parser timeout diagnostics', pull_request={})]
        projected = [project_issue(r) for r in rows]
        candidates = rank_candidates(projected)
        self.assertEqual(candidates[1], [(3, 'exact_content'), (2, 'exact_title'), (4, 'lexical_title')])
        self.assertEqual(rank_candidates(list(reversed(projected))), candidates)
        self.assertNotIn(7, candidates)
        self.assertTrue(all(len(values) <= 3 for values in candidates.values()))
        self.assertTrue(all(number not in (6, 7) for values in candidates.values() for number, _ in values))

    def test_provider_error_is_sanitized(self):
        def get(path, query):
            raise ValueError('untrusted provider content')
        result = collect(get, canonical=CANONICAL)
        self.assertEqual(result['disposition'], 'hold')
        self.assertNotIn('untrusted provider content', json.dumps(result))


if __name__ == '__main__':
    unittest.main()
