"""Render bounded, data-only CI observations without inventing test results."""

import html
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile


OUTCOMES = {'success', 'failure', 'cancelled', 'skipped', 'not_run', 'unknown'}


def _unique(pairs):
    value = {}
    for key, item in pairs:
        if key in value:
            raise ValueError('duplicate_summary_field')
        value[key] = item
    return value


def _json(raw, kind):
    if not isinstance(raw, str) or len(raw.encode('utf-8')) > 16384:
        raise ValueError('invalid_summary_size')
    value = json.loads(raw, object_pairs_hook=_unique)
    if not isinstance(value, kind) or len(value) > 40:
        raise ValueError('invalid_summary_collection')
    return value


def _text(value):
    if (not isinstance(value, str) or not 0 < len(value) <= 300
            or any(ord(char) < 32 or ord(char) == 127 for char in value)):
        raise ValueError('invalid_summary_text')
    return value


def receipt(*, repository, source_sha, run_id, run_attempt, job, outcome,
            checks, counts='{}', caches='[]', receipts='[]'):
    if (not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', repository)
            or any(part in {'.', '..'} for part in repository.split('/'))
            or not re.fullmatch(r'[1-9][0-9]*', run_id)
            or not re.fullmatch(r'[1-9][0-9]*', run_attempt)
            or source_sha is not None and not re.fullmatch(r'[0-9a-f]{40}', source_sha)
            or outcome not in OUTCOMES):
        raise ValueError('invalid_summary_identity')
    _text(job)
    check_rows = _json(checks, list)
    for row in check_rows:
        if not isinstance(row, dict) or set(row) - {'name', 'outcome', 'skip_reason'}:
            raise ValueError('invalid_check')
        _text(row.get('name'))
        if row.get('outcome') not in OUTCOMES:
            raise ValueError('invalid_check_outcome')
        if row['outcome'] in {'skipped', 'not_run'}:
            _text(row.get('skip_reason'))
        elif 'skip_reason' in row:
            row.pop('skip_reason')
    if len({row['name'] for row in check_rows}) != len(check_rows):
        raise ValueError('duplicate_check_name')
    count_rows = _json(counts, dict)
    if count_rows and (set(count_rows) != {'passed', 'failed', 'skipped'}
                       or any(type(n) is not int or not 0 <= n <= 1000000000
                              for n in count_rows.values())):
        raise ValueError('invalid_test_counts')
    cache_rows = _json(caches, list)
    for row in cache_rows:
        if not isinstance(row, dict) or set(row) != {'name', 'outcome', 'hit'}:
            raise ValueError('invalid_cache_observation')
        _text(row['name'])
        if row['outcome'] not in OUTCOMES or row['hit'] not in {'true', 'false', ''}:
            raise ValueError('invalid_cache_observation')
        row['result'] = ('not_attempted' if row['outcome'] in {'skipped', 'not_run'}
                         else 'unknown' if row['outcome'] != 'success'
                         else {'true': 'provider_output_true', 'false': 'provider_output_false',
                               '': 'provider_output_unavailable'}[row['hit']])
    run_url = f'https://github.com/{repository}/actions/runs/{run_id}'
    links = _json(receipts, list)
    for row in links:
        if not isinstance(row, dict) or set(row) != {'name', 'url'}:
            raise ValueError('invalid_receipt_link')
        _text(row['name'])
        if not isinstance(row['url'], str) or not re.fullmatch(
                re.escape(run_url) + r'/artifacts/[1-9][0-9]*', row['url']):
            raise ValueError('invalid_receipt_link')
    return {'schema_version': 1, 'repository': repository, 'source_sha': source_sha,
            'run_id': int(run_id), 'run_attempt': int(run_attempt), 'run_url': run_url,
            'job': job, 'observed_outcome': outcome, 'checks': check_rows,
            'check_counts': {state: sum(row['outcome'] == state for row in check_rows)
                             for state in sorted({row['outcome'] for row in check_rows})},
            'test_counts': count_rows or None, 'caches': cache_rows, 'receipts': links,
            'scope': 'observed_before_summary', 'qualification_claimed': False}


def _escape(value):
    escaped = html.escape(str(value))
    for character in '|`[]*\\':
        escaped = escaped.replace(character, f'&#{ord(character)};')
    return escaped


def markdown(value):
    lines = ['## CI job summary', '',
             f"- Tested checkout: `{value['source_sha'] or 'unavailable'}`",
             f"- Run: [{value['run_id']}, attempt {value['run_attempt']}]({value['run_url']})",
             f"- Job: {_escape(value['job'])}",
             f"- Status when reported: **{value['observed_outcome']}**", '',
             '| Check | Outcome | Skip reason |', '| --- | --- | --- |']
    for row in value['checks']:
        lines.append('| ' + ' | '.join(_escape(row.get(k, ''))
                                      for k in ('name', 'outcome', 'skip_reason')) + ' |')
    lines += ['', 'Check outcomes: ' + (', '.join(
        f'{state}={count}' for state, count in value['check_counts'].items())
        or 'none supplied.')]
    counts = value['test_counts']
    lines += ['', 'Test counts: ' + (', '.join(f'{k}={v}' for k, v in counts.items())
                                    if counts else 'not reported; check outcomes are not test counts.')]
    lines += ['', 'Cache observations (raw provider cache-hit outputs): ' + (', '.join(
        f"{_escape(row['name'])}: {row['result']}" for row in value['caches'])
        if value['caches'] else 'not reported.')]
    lines += ['', 'Retained receipts:']
    lines += ([f"- <a href=\"{row['url']}\">{_escape(row['name'])}</a>"
               for row in value['receipts']] or ['- No successful artifact upload was supplied.'])
    return '\n'.join(lines) + '\n'


def main():
    env = os.environ
    source = subprocess.run(['git', '-C', env['GITHUB_WORKSPACE'], 'rev-parse', '--verify', 'HEAD'],
                            text=True, capture_output=True, check=False, timeout=10)
    source_sha = source.stdout.strip() if source.returncode == 0 else None
    value = receipt(repository=env['GITHUB_REPOSITORY'], source_sha=source_sha,
                    run_id=env['GITHUB_RUN_ID'], run_attempt=env['GITHUB_RUN_ATTEMPT'],
                    job=env['GITHUB_JOB'], outcome=env['SUMMARY_OUTCOME'],
                    checks=env['SUMMARY_CHECKS'], counts=env['SUMMARY_COUNTS'],
                    caches=env['SUMMARY_CACHES'], receipts=env['SUMMARY_RECEIPTS'])
    descriptor, path = tempfile.mkstemp(prefix='ci-job-summary-', suffix='.json',
                                        dir=env['RUNNER_TEMP'])
    with os.fdopen(descriptor, 'w', encoding='utf-8') as stream:
        json.dump(value, stream, indent=2, sort_keys=True)
        stream.write('\n')
    with Path(env['GITHUB_STEP_SUMMARY']).open('a', encoding='utf-8') as stream:
        stream.write(markdown(value))
    with Path(env['GITHUB_OUTPUT']).open('a', encoding='utf-8') as stream:
        stream.write(f'receipt-path={path}\n')


if __name__ == '__main__':
    main()
