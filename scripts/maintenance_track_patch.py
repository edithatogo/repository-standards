"""Render an advisory exact-line patch from a freshly reconciled source report."""

import hashlib
import re

TRACK = 'conductor/tracks/frontier_03_managed_remediation_20261113/completion-acceptance.md'


def digest(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def sha(value):
    return isinstance(value, str) and re.fullmatch(r'[0-9a-f]{40}', value) is not None


def positive(value):
    return type(value) is int and 0 < value < 2**63


def build_track_patch(report, tasks, track, revision):
    """No artifact confers write authority; the caller must revalidate before applying."""
    held = {'status': 'held', 'write_authorized': False}
    try:
        if (not sha(revision) or report['schema_version'] != 1
                or report['scope'] != 'central_source_criteria_only'
                or report['revision'] != revision or report['observation_complete'] is not True
                or any(report[k] is not False for k in ('write_authorized', 'close_authorized',
                                                        'operational_acceptance_verified'))
                or not isinstance(tasks, list) or not 1 <= len(tasks) <= 8
                or not isinstance(report['criteria'], list) or len(report['criteria']) != len(tasks)
                or not isinstance(track, str) or not 0 < len(track.encode('utf-8')) <= 256 * 1024
                or '\r' in track or not track.endswith('\n')):
            return held
        original = track.splitlines(keepends=True)
        updated = list(original)
        base_digest = digest(track)
        ids, lines, changes, selected = set(), set(), {}, []
        for task, row in zip(tasks, report['criteria'], strict=True):
            line = task['line']
            identity = task['id']
            if (not isinstance(identity, str) or not re.fullmatch(r'[a-z0-9-]{1,80}', identity)
                    or not isinstance(line, str) or not 0 < len(line) <= 500 or not line.isprintable()
                    or identity in ids or line in lines or not all(positive(task[k]) for k in ('issue', 'pr'))
                    or any(row[k] != task[k] for k in ('id', 'issue', 'pr'))):
                return held
            ids.add(identity)
            lines.add(line)
            change = row.get('track_change')
            if change is None:
                continue
            before, after = '- [ ] ' + line, '- [x] ' + line
            runs = row['evidence_run_ids']
            if (row['outcome'] != 'eligible_completion' or not sha(row['merged_revision'])
                    or not isinstance(runs, list) or not 1 <= len(runs) <= 16 or not all(map(positive, runs))
                    or change != {'path': TRACK, 'revision': revision, 'body_sha256': base_digest,
                                  'before': before, 'after': after}
                    or original.count(before + '\n') != 1 or after + '\n' in original):
                return held
            index = original.index(before + '\n')
            updated[index] = after + '\n'
            changes[index] = (before, after)
            selected.append(identity)
        # Explicit zero-context hunks reveal only the reviewed checkbox lines.
        patch = ''
        if changes:
            patch = f'--- a/{TRACK}\n+++ b/{TRACK}\n' + ''.join(
                f'@@ -{i + 1} +{i + 1} @@\n-{before}\n+{after}\n'
                for i, (before, after) in sorted(changes.items()))
        return {'status': 'proposed' if changes else 'no_change', 'write_authorized': False,
                'path': TRACK, 'revision': revision, 'base_sha256': base_digest,
                'result_sha256': digest(''.join(updated)), 'criteria': selected, 'patch': patch}
    except (AttributeError, KeyError, TypeError, ValueError, RecursionError):
        return held
