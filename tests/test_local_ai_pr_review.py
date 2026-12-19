"""Synthetic controls for untrusted role responses and head-side anchors."""
import json
import unittest

from local_ai_pr_review import ReviewError, validate_review


class LocalAIReviewTests(unittest.TestCase):
    def setUp(self):
        self.hunks = {'src/example.py': [(10, ('if count:', '    allocate(count)')),
                                        (20, ('return count',))]}
        self.finding = {'severity': 'high', 'path': 'src/example.py',
                        'start_line': 10, 'end_line': 11,
                        'impact': 'Negative counts reach allocation',
                        'evidence': 'The truthiness check accepts negatives',
                        'expected_text': 'if count:\n    allocate(count)',
                        'replacement_text': 'if count > 0:\n    allocate(count)'}
        self.response = {'schema_version': 1, 'role': 'security',
                         'status': 'reviewed', 'findings': [self.finding]}

    def check(self, response):
        return validate_review(json.dumps(response).encode(), role='security',
                               head_hunks=self.hunks)

    def test_valid_exact_multiline_anchor(self):
        self.assertEqual(self.check(self.response), self.response)
        self.assertEqual(self.check(dict(self.response, status='abstain', findings=[]))['findings'], [])

    def test_reject_malformed_or_ambiguous_wire(self):
        raw = json.dumps(self.response).encode()
        for candidate in (b'', b'\xff', raw + b' {}', b' ' * 65537,
                          b'[' * 2000 + b']' * 2000,
                          raw.replace(b'"schema_version": 1', b'"schema_version": 1, "schema_version": 1'),
                          raw.replace(b'"schema_version": 1', b'"schema_version": NaN'),
                          raw.replace(b'"schema_version": 1', b'"schema_version": 1.0'),
                          raw.replace(b'"schema_version": 1', b'"schema_version": 1e999')):
            with self.subTest(candidate_size=len(candidate)), self.assertRaises(ReviewError):
                validate_review(candidate, role='security', head_hunks=self.hunks)

    def test_role_and_schema_cannot_grant_authority(self):
        for change in ({'role': 'architecture'}, {'schema_version': True},
                       {'findings': [self.finding] * 4}, {'approve': True},
                       {'status': 'abstain'}):
            with self.subTest(change=change), self.assertRaises(ReviewError):
                self.check(dict(self.response, **change))

    def test_reject_path_and_line_mismatch(self):
        for change in ({'path': '../src/example.py'}, {'path': '/src/example.py'},
                       {'path': 'src//example.py'}, {'path': 'src/./example.py'},
                       {'path': 'src/example.py\n'}, {'path': 'missing.py'},
                       {'start_line': 11, 'end_line': 10}, {'start_line': True},
                       {'start_line': 9}, {'end_line': 20}, {'end_line': 12},
                       {'expected_text': 'old content'},
                       {'replacement_text': self.finding['expected_text']},
                       {'impact': '\ud800'}):
            with self.subTest(change=change), self.assertRaises(ReviewError):
                self.check(dict(self.response, findings=[dict(self.finding, **change)]))

    def test_unsafe_path_rejected_even_if_in_context(self):
        path = '../src/example.py'
        self.hunks[path] = self.hunks['src/example.py']
        with self.assertRaises(ReviewError):
            self.check(dict(self.response, findings=[dict(self.finding, path=path)]))

    def test_adjacent_hunks_do_not_authorize_cross_hunk_range(self):
        self.hunks['src/example.py'] = [(10, ('if count:',)), (11, ('    allocate(count)',))]
        with self.assertRaises(ReviewError):
            self.check(self.response)

    def test_ambiguous_anchors_hold(self):
        self.hunks['src/example.py'].append(self.hunks['src/example.py'][0])
        with self.assertRaises(ReviewError):
            self.check(self.response)

    def test_rejection_does_not_expose_input(self):
        with self.assertRaisesRegex(ReviewError, '^invalid_review_schema$'):
            self.check(dict(self.response, unexpected='private-marker'))


if __name__ == '__main__':
    unittest.main()
