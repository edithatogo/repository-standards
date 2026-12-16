import copy
import unittest
from pathlib import Path

import yaml

from maintenance_completion import ROOT, publish_receipt
from test_maintenance_completion import Provider, TASK


class ReceiptProvider(Provider):
    def __init__(self):
        super().__init__()
        self.issue['comments'] = 0
        self.comments = []
        self.posts = []
        self.lose_response = False
        self.no_delivery = False

    def get(self, path):
        if path == ROOT + '/issues/283/comments?per_page=100':
            return copy.deepcopy(self.comments)
        return copy.deepcopy(super().get(path))

    def post(self, path, payload):
        self.posts.append((path, payload))
        if not self.no_delivery:
            self.comments.append({'id': 456, 'body': payload['body'],
                'user': {'id': 41898282, 'login': 'github-actions[bot]', 'type': 'Bot'}})
            self.issue['comments'] += 1
        if self.lose_response or self.no_delivery:
            raise ValueError('provider response unavailable')
        return copy.deepcopy(self.comments[-1])

    def publish(self, report=None, enabled=True):
        return publish_receipt(self.get, self.post, self.run() if report is None else report,
                               [TASK], enabled=enabled)


class ReceiptTests(unittest.TestCase):
    def test_append_only_one_receipt_and_deduplicate(self):
        p = ReceiptProvider()
        original = p.issue['body']
        receipt = p.publish()
        self.assertEqual(receipt['outcome'], 'receipt_recorded')
        self.assertEqual(receipt['comment_id'], 456)
        self.assertEqual(p.posts[0][0], ROOT + '/issues/283/comments')
        self.assertEqual(p.issue['body'], original)
        self.assertEqual(p.issue['state'], 'open')
        self.assertFalse(receipt['checklist_updated'])
        self.assertFalse(receipt['close_authorized'])
        self.assertEqual(p.publish()['outcome'], 'already_recorded')
        self.assertEqual(len(p.posts), 1)

    def test_disabled_or_unverified_never_posts(self):
        for scenario in ('disabled', 'unreceived', 'checked', 'stale_main'):
            with self.subTest(scenario=scenario):
                p = ReceiptProvider()
                if scenario == 'unreceived':
                    p.pr['merged'] = False
                if scenario == 'checked':
                    p.issue['body'] = p.issue['body'].replace('[ ]', '[x]')
                report = p.run()
                if scenario == 'stale_main':
                    p.main = 'e' * 40
                result = p.publish(report, enabled=scenario != 'disabled')
                self.assertFalse(result['request_attempted'])
                self.assertFalse(p.posts)

    def test_incomplete_report_has_explicit_hold(self):
        p = ReceiptProvider()
        result = p.publish({'observation_complete': False, 'criteria': []})
        self.assertEqual(result['outcome'], 'held_stale_or_incomplete_report')
        self.assertFalse(p.posts)

    def test_recorded_first_criterion_does_not_retarget_next_receipt(self):
        first = ReceiptProvider()
        self.assertEqual(first.publish()['outcome'], 'receipt_recorded')
        second = ReceiptProvider()
        task2 = dict(TASK, id='second-source', issue=285, line='Receive second source only.')
        second.issue.update(number=285, id=124, body='- [ ] Receive second source only.\n')
        # Independent evidence has already been collected for each criterion.
        report = first.run()
        row = copy.deepcopy(report['criteria'][0])
        row.update(id=task2['id'], issue=285)
        from maintenance_completion import checkbox
        row['issue_change'] = dict(checkbox(second.issue['body'], task2['line']),
                                   issue_id=124, updated_at=second.issue['updated_at'])
        report['criteria'].append(row)
        def get(path):
            if path == ROOT + '/issues/285':
                return copy.deepcopy(second.issue)
            if path == ROOT + '/issues/285/comments?per_page=100':
                return copy.deepcopy(second.comments)
            return first.get(path)
        result = publish_receipt(get, second.post, report, [TASK, task2], enabled=True)
        self.assertEqual(result['outcome'], 'receipt_recorded')
        self.assertEqual(result['criterion'], 'second-source')
        self.assertEqual(second.posts[0][0], ROOT + '/issues/285/comments')
        self.assertEqual(len(first.posts), 1)

    def test_issue_changes_and_incomplete_comments_hold(self):
        for scenario in ('body', 'timestamp', 'count', 'overflow', 'closed'):
            with self.subTest(scenario=scenario):
                p = ReceiptProvider()
                report = p.run()
                if scenario == 'body':
                    p.issue['body'] += '\nNew owner text'
                elif scenario == 'timestamp':
                    p.issue['updated_at'] += 'changed'
                elif scenario == 'count':
                    p.issue['comments'] = 1
                elif scenario == 'overflow':
                    p.issue['comments'] = 101
                else:
                    p.issue['state'] = 'closed'
                self.assertTrue(p.publish(report)['outcome'].startswith('held'))
                self.assertFalse(p.posts)

    def test_reserve_capacity_for_readback_and_deduplicate_at_limit(self):
        p = ReceiptProvider()
        p.comments = [{'id': 1000+i, 'body': 'Unrelated comment'} for i in range(99)]
        p.issue['comments'] = 99
        self.assertEqual(p.publish()['outcome'], 'receipt_recorded')
        self.assertEqual(p.issue['comments'], 100)
        self.assertEqual(p.publish()['outcome'], 'already_recorded')
        self.assertEqual(len(p.posts), 1)
        p = ReceiptProvider()
        p.comments = [{'id': 1000+i, 'body': 'Unrelated comment'} for i in range(100)]
        p.issue['comments'] = 100
        self.assertEqual(p.publish()['outcome'], 'held_comment_inventory')
        self.assertFalse(p.posts)

    def test_ambiguous_write_reads_back_without_resend(self):
        p = ReceiptProvider()
        p.lose_response = True
        r = p.publish()
        self.assertEqual(r['outcome'], 'receipt_recorded')
        self.assertFalse(r['request_acknowledged'])
        self.assertEqual(len(p.posts), 1)
        p = ReceiptProvider()
        p.no_delivery = True
        r = p.publish()
        self.assertEqual(r['outcome'], 'held_receipt_unconfirmed')
        self.assertTrue(r['request_attempted'])
        self.assertEqual(len(p.posts), 1)

    def test_spoofed_or_modified_receipt_holds(self):
        for scenario in ('actor', 'body', 'duplicate'):
            with self.subTest(scenario=scenario):
                p = ReceiptProvider()
                self.assertEqual(p.publish()['outcome'], 'receipt_recorded')
                if scenario == 'actor':
                    p.comments[0]['user']['id'] = 99
                elif scenario == 'body':
                    p.comments[0]['body'] += ' tampered'
                else:
                    p.comments.append(dict(p.comments[0], id=789))
                    p.issue['comments'] = 2
                self.assertEqual(p.publish()['outcome'], 'held_receipt_conflict')
                self.assertEqual(len(p.posts), 1)

    def test_issue_race_before_post_holds(self):
        p = ReceiptProvider()
        report = p.run()
        original = p.get
        def get(path):
            result = original(path)
            if '/comments?' in path:
                p.issue['body'] += ' owner changed\n'
            return result
        p.get = get
        self.assertEqual(p.publish(report)['outcome'], 'held_issue_changed')
        self.assertFalse(p.posts)

    def test_workflow_only_manual_opt_in_append_authority(self):
        workflow = yaml.load((Path(__file__).resolve().parents[1] / '.github/workflows/estate-merge-conflicts.yml').read_text(), Loader=yaml.BaseLoader)
        job = workflow['jobs']['completion-publish']
        self.assertEqual(job['permissions'], {'contents': 'read', 'actions': 'read', 'issues': 'write', 'pull-requests': 'read'})
        self.assertIn("github.event_name == 'workflow_dispatch'", job['if'])
        self.assertIn("vars.MAINTENANCE_COMPLETION_RECEIPTS_ENABLED == 'true'", job['if'])
        self.assertEqual(job['needs'], 'completion')
        self.assertEqual(job['steps'][0]['with']['persist-credentials'], 'false')
        self.assertNotIn('secrets.', str(job))
        self.assertIn('--publish-receipt', job['steps'][2]['run'])
