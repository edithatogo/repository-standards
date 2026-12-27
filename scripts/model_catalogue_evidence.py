#!/usr/bin/env python3
"""Authenticate a bounded public catalogue report; report held evaluation readiness."""

import argparse
import hashlib
import io
import json
import re
import time
import zipfile
import zlib
from datetime import datetime, timedelta, timezone
from pathlib import Path

from model_catalogue_watch import QUERIES, ORDERS, SEEDS, LIMIT, MODEL_ID, FORMATS, PERMISSIVE_HINTS, LEGACY_CREATION
from model_candidate_review import ROLE_METRICS
from model_role_admission import validate_registry
from model_review_queue import local_review_queue, free_router_review


REPOSITORY = 'edithatogo/repository-standards'
REPOSITORY_ID = 1318044577
WORKFLOW = '.github/workflows/model-catalogue-surveillance.yml'
WORKFLOW_ID = 434441951
MAX_ARCHIVE = 256 * 1024
MAX_JSON = 512 * 1024
MAX_AGE = timedelta(days=8)
PRODUCER_PINS = {
    WORKFLOW: 'c6761a05c6c8cdabcf61d85eb7d1d36adc3b9f9d',
    'scripts/free_inference.py': 'd538884c57ce5a548b9320a1c726da876b5dabb5',
    'tests/test_free_inference.py': 'a3bcbe52ebe7d202b2cd49d0db64b883a376e52f',
    'scripts/model_catalogue_watch.py': '0c6d75b22a11b10068a7fa715bda3d92466c736e',
    'tests/test_model_catalogue_watch.py': 'a4e7c20dfe5d6786ee0bc7142e15b25457e65ce2',
    'scripts/bounded_process.py': '920ce8ee81d9bd5c15dbb5fa73e95926884c48eb',
    'scripts/model_candidate_review.py': 'dc2efee50d958fc2dc1ea76168bb9e6ac20fb114',
    'scripts/paired_maintenance_evaluation.py': '439044bfb1be025ecc52f6c8178a07388385ecfa',
}
RUN_FIELDS = ('id', 'run_attempt', 'workflow_id', 'path', 'event', 'head_branch', 'head_sha',
              'status', 'conclusion', 'created_at', 'run_started_at', 'updated_at')
ARTIFACT_FIELDS = ('id', 'name', 'expired', 'size_in_bytes', 'digest', 'created_at', 'workflow_run')
HINTS = ('license_review', 'custom_code_review', 'format_unobserved', 'size_unobserved',
         'outside_initial_cpu_parameter_budget', 'chronology_review')


class EvidenceError(ValueError):
    """Fixed reason code without raw provider content."""


def _require(condition, reason):
    if not condition:
        raise EvidenceError(reason)


def _id(value):
    return type(value) is int and 0 < value < 2**63


def _sha(value):
    return isinstance(value, str) and re.fullmatch(r'[0-9a-f]{40}', value) is not None


def _time(value):
    _require(isinstance(value, str) and re.fullmatch(
        r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,6})?(?:Z|\+00:00)', value), 'invalid_timestamp')
    try:
        return datetime.fromisoformat(value.replace('Z', '+00:00'))
    except ValueError:
        raise EvidenceError('invalid_timestamp') from None


def _shape(value, fields):
    return type(value) is dict and set(value) == set(fields)


def _context(repository, repository_id, now):
    _require(repository == REPOSITORY and type(repository_id) is int and repository_id == REPOSITORY_ID
             and isinstance(now, datetime) and now.utcoffset() == timedelta(0), 'invalid_trusted_context')


def _run_identity(run):
    _require(isinstance(run, dict), 'invalid_run_identity')
    repo, head = run.get('repository'), run.get('head_repository')
    _require(isinstance(repo, dict) and isinstance(head, dict) and _id(repo.get('id'))
             and repo['id'] == REPOSITORY_ID and repo.get('full_name') == REPOSITORY
             and _id(head.get('id')) and head['id'] == REPOSITORY_ID
             and _id(run.get('id')) and _id(run.get('run_attempt'))
             and _id(run.get('workflow_id')) and run['workflow_id'] == WORKFLOW_ID
             and run.get('path') == WORKFLOW and run.get('head_branch') == 'main'
             and run.get('event') in ('push', 'schedule', 'workflow_dispatch')
             and _sha(run.get('head_sha')), 'invalid_run_identity')


def _listing(value, field):
    _require(isinstance(value, dict), 'invalid_listing')
    count, rows = value.get('total_count'), value.get(field)
    _require(type(count) is int and 0 <= count <= 100 and isinstance(rows, list) and len(rows) == count,
             'incomplete_listing')
    _require(all(isinstance(row, dict) and _id(row.get('id')) for row in rows)
             and len({row['id'] for row in rows}) == count, 'invalid_listing_identity')
    return rows


def select_monthly_run(get, *, repository, repository_id, now):
    """Bounded recent window; never choose an older success over a newer failed run."""
    _context(repository, repository_id, now)
    start, end = now - MAX_AGE, now
    fmt = '%Y-%m-%dT%H:%M:%SZ'
    rows = _listing(get(f'repos/{repository}/actions/workflows/{WORKFLOW_ID}/runs', {
        'branch': 'main', 'created': f'{start.strftime(fmt)}..{end.strftime(fmt)}',
        'per_page': 100, 'page': 1}), 'workflow_runs')
    for row in rows:
        _run_identity(row)
        _require(start <= _time(row.get('created_at')) <= end, 'outside_selection_window')
    scheduled = [row for row in rows if row['event'] == 'schedule']
    _require(bool(scheduled), 'scheduled_catalogue_missing')
    def order(row):
        return (_time(row['created_at']), row['id'])
    latest, recent_schedule = max(rows, key=order), max(scheduled, key=order)
    if latest['id'] != recent_schedule['id']:
        _require(recent_schedule.get('status') == 'completed' and recent_schedule.get('conclusion') == 'success',
                 'scheduled_catalogue_unsuccessful')
    return latest['id'], latest['run_attempt'], latest['head_sha']


def select_push_run(get, *, revision, repository, repository_id, sleep=time.sleep):
    """Wait briefly for the exact receiving-main producer; never use an older run."""
    _require(repository == REPOSITORY and type(repository_id) is int and repository_id == REPOSITORY_ID
             and _sha(revision), 'invalid_trusted_context')
    path = f'repos/{repository}/actions/workflows/{WORKFLOW_ID}/runs'
    for index in range(12):
        rows = _listing(get(path, {'branch': 'main', 'event': 'push', 'head_sha': revision,
                                   'per_page': 100, 'page': 1}), 'workflow_runs')
        for row in rows:
            _run_identity(row)
            _require(row['event'] == 'push' and row['head_sha'] == revision, 'wrong_push_producer')
        _require(len(rows) <= 1, 'ambiguous_push_producer')
        if rows and rows[0].get('status') == 'completed':
            row = rows[0]
            _require(row.get('conclusion') == 'success', 'producer_not_successful')
            return row['id'], row['run_attempt'], row['head_sha']
        if index < 11:
            sleep(10)
    raise EvidenceError('push_producer_not_completed')


def _unique(pairs):
    result = {}
    for key, value in pairs:
        _require(key not in result, 'duplicate_json_key')
        result[key] = value
    return result


def _nonfinite(_):
    raise EvidenceError('nonfinite_json')


def _read_archive(raw, filename='model-catalogue.json'):
    _require(isinstance(raw, bytes) and 0 < len(raw) <= MAX_ARCHIVE, 'archive_size')
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            entries = archive.infolist()
            _require(len(entries) == 1, 'archive_inventory')
            entry = entries[0]
            _require(entry.filename == filename and not entry.is_dir() and not entry.flag_bits & 1
                     and 0 < entry.file_size <= MAX_JSON
                     and entry.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED), 'archive_inventory')
            with archive.open(entry) as stream:
                content = stream.read(MAX_JSON + 1)
            _require(len(content) == entry.file_size and len(content) <= MAX_JSON, 'archive_size')
        return json.loads(content.decode('utf-8'), object_pairs_hook=_unique, parse_constant=_nonfinite)
    except EvidenceError:
        raise
    except (ValueError, OSError, RuntimeError, EOFError, zipfile.BadZipFile, RecursionError, zlib.error):
        raise EvidenceError('invalid_archive') from None


def _candidate(row):
    fields = ('id', 'revision', 'created_at', 'reported_created_at', 'creation_date_status', 'last_modified',
              'declared_licenses', 'status', 'format_hints', 'parameter_count_hint', 'pipeline_tag', 'screening_holds')
    _require(_shape(row, fields), 'invalid_candidate')
    name, revision = row['id'], row['revision']
    _require(isinstance(name, str) and MODEL_ID.fullmatch(name) and not any(
        part.endswith(('.', '-')) or '..' in part or '--' in part for part in name.split('/'))
        and _sha(revision) and row['status'] == 'unqualified', 'invalid_candidate')
    licenses, formats, holds = row['declared_licenses'], row['format_hints'], row['screening_holds']
    _require(isinstance(licenses, list) and len(licenses) <= 1000 and all(isinstance(x, str) and re.fullmatch(
        r'[a-zA-Z0-9][a-zA-Z0-9.+-]{0,63}', x) for x in licenses) and len(set(licenses)) == len(licenses)
        and isinstance(formats, list) and all(x in FORMATS for x in formats) and len(set(formats)) == len(formats)
        and isinstance(holds, list) and all(x in HINTS for x in holds) and len(set(holds)) == len(holds),
        'invalid_screening')
    count, pipeline = row['parameter_count_hint'], row['pipeline_tag']
    _require((count is None or type(count) is int and 0 < count < 10**15)
             and (pipeline is None or isinstance(pipeline, str) and re.fullmatch(r'[a-z0-9-]{1,60}', pipeline)),
             'invalid_screening')
    reported, modified = _time(row['reported_created_at']), _time(row['last_modified'])
    legacy = reported.isoformat() in LEGACY_CREATION
    inverted = not legacy and reported > modified
    expected = set()
    if len(licenses) != 1 or licenses[0] not in PERMISSIVE_HINTS:
        expected.add('license_review')
    if not formats:
        expected.add('format_unobserved')
    if count is None:
        expected.add('size_unobserved')
    elif count > 8_000_000_000:
        expected.add('outside_initial_cpu_parameter_budget')
    if inverted:
        expected.add('chronology_review')
        _require(row['created_at'] is None and row['creation_date_status'] == 'inverted_chronology',
                 'invalid_creation_date')
    elif legacy:
        _require(row['created_at'] is None and row['creation_date_status'] == 'legacy_backfill_possible',
                 'invalid_creation_date')
    else:
        _require(row['creation_date_status'] == 'provider_reported' and row['created_at'] == row['reported_created_at']
                 and reported <= modified, 'invalid_creation_date')
    _require(set(holds) - {'custom_code_review'} == expected, 'contradictory_screening')
    return name.casefold()


def _readiness(data, registry, *, started, uploaded):
    fields = ('schema_version', 'observed_at', 'all_queries_observed', 'all_seed_observations_complete',
              'all_sources_observed', 'catalogue_complete', 'inference_authorized', 'promotion_authorized',
              'write_authorized', 'roles', 'seed_observations')
    _require(_shape(data, fields) and type(data['schema_version']) is int and data['schema_version'] == 3
             and all(data[k] is True for k in ('all_queries_observed', 'all_seed_observations_complete', 'all_sources_observed'))
             and all(data[k] is False for k in ('catalogue_complete', 'inference_authorized', 'promotion_authorized', 'write_authorized')),
             'invalid_catalogue_scope')
    observed = _time(data['observed_at'])
    _require(started <= observed and observed.replace(microsecond=0) <= uploaded, 'outside_run_window')
    policies = validate_registry(registry)
    _require(_shape(data['roles'], QUERIES) and _shape(data['seed_observations'], SEEDS)
             and set(policies) == set(QUERIES) == set(ROLE_METRICS), 'role_taxonomy_mismatch')
    seeds, roles, candidates, global_rows = data['seed_observations'], {}, {}, {}
    for label, (_, _, pin) in SEEDS.items():
        seed = seeds[label]
        _require(isinstance(seed, dict) and seed.get('expected_revision') == pin, 'invalid_seed')
        state = seed.get('status')
        if state == 'access_excluded':
            _require(_shape(seed, ('status', 'expected_revision')), 'invalid_seed')
        else:
            _require(_shape(seed, ('status', 'expected_revision', 'observed_revision')) and _sha(seed['observed_revision']),
                     'invalid_seed')
            expected = 'observed' if pin is None else 'same_revision' if seed['observed_revision'] == pin else 'revision_changed'
            _require(state == expected, 'invalid_seed_state')
    for role, query in QUERIES.items():
        report = data['roles'][role]
        expected_seeds = {label: seeds[label]['status'] for label, (_, assigned, _) in SEEDS.items() if role in assigned}
        _require(_shape(report, ('queries', 'failure_reasons', 'query', 'status', 'benchmark_state',
                                'seed_sources', 'all_sources_observed', 'candidates'))
                 and report['queries'] == dict.fromkeys(ORDERS, 'observed') and report['failure_reasons'] == {}
                 and report['query'] == query and report['status'] == 'observed' and report['benchmark_state'] == 'not_run'
                 and report['all_sources_observed'] is True and report['seed_sources'] == expected_seeds,
                 'incomplete_role_observation')
        rows = report['candidates']
        _require(isinstance(rows, list) and len(rows) <= len(ORDERS) * LIMIT + len(expected_seeds), 'candidate_budget')
        seen = {}
        for row in rows:
            key = _candidate(row)
            _require(key not in seen and (key not in global_rows or global_rows[key] == row), 'candidate_conflict')
            seen[key] = row
            global_rows[key] = row
        candidates[role] = seen
        policy = policies[role]
        roles[role] = {'status': 'hold_missing_admission' if seen else 'hold_no_candidates',
                       'candidate_count': len(seen), 'screening_clear_count': sum(not r['screening_holds'] for r in rows),
                       'quality_metric': ROLE_METRICS[role], 'review_days': policy['review_days'],
                       'baseline': policy['baseline'], 'benchmark_state': 'not_run'}
    for label, (name, assigned, _) in SEEDS.items():
        state = seeds[label]
        key = name.casefold()
        if state['status'] == 'access_excluded':
            _require(key not in global_rows, 'excluded_candidate')
        else:
            _require(all(key in candidates[role] and candidates[role][key]['id'] == name
                         and candidates[role][key]['revision'] == state['observed_revision'] for role in assigned),
                     'seed_candidate_mismatch')
    for role, rows in candidates.items():
        roles[role]['review_queue'] = local_review_queue(role, list(rows.values()), SEEDS, seeds)
    return {'observed_at': data['observed_at'], 'distinct_candidates': len(global_rows), 'roles': roles,
            'experimental_pin_state': seeds['nli_experimental']['status'],
            'registry_sha256': hashlib.sha256(json.dumps(registry, sort_keys=True, separators=(',', ':')).encode()).hexdigest()}


def _verified_archive(get, download, authenticate, *, repository, repository_id, run, rows,
                      name, member, started, finished, describe):
    """Authenticate one bounded archive from the already pinned producer run."""
    run_id = run['id']
    prefix = f'repos/{repository}/actions'
    matches = [row for row in rows if row.get('name') == f"{name}-{run_id}-{run['run_attempt']}"]
    _require(len(matches) == 1, 'catalogue_artifact_missing_or_ambiguous')
    artifact = matches[0]
    arun = artifact.get('workflow_run')
    _require(isinstance(arun, dict) and all(_id(arun.get(k)) for k in ('id', 'repository_id', 'head_repository_id'))
             and arun['id'] == run_id and arun['repository_id'] == repository_id and arun['head_repository_id'] == repository_id
             and arun.get('head_branch') == 'main' and arun.get('head_sha') == run['head_sha']
             and artifact.get('expired') is False and type(artifact.get('size_in_bytes')) is int
             and 0 < artifact['size_in_bytes'] <= MAX_ARCHIVE and isinstance(artifact.get('digest'), str)
             and re.fullmatch(r'sha256:[0-9a-f]{64}', artifact['digest']), 'invalid_artifact_identity')
    uploaded = _time(artifact.get('created_at'))
    _require(started <= uploaded <= finished, 'invalid_artifact_window')
    raw = download(f"{prefix}/artifacts/{artifact['id']}/zip", MAX_ARCHIVE)
    _require(isinstance(raw, bytes) and len(raw) == artifact['size_in_bytes'], 'archive_size')
    digest = hashlib.sha256(raw).hexdigest()
    _require(artifact['digest'] == 'sha256:' + digest, 'archive_digest_mismatch')
    report = describe(_read_archive(raw, member), started=started, uploaded=uploaded)
    try:
        verified = authenticate(raw, expected_digest=digest, producer_repository=repository,
                                producer_revision=run['head_sha'], workflow=WORKFLOW.rsplit('/', 1)[1],
                                expected_run_id=run_id, expected_run_attempt=run['run_attempt'])
    except ValueError:
        raise EvidenceError('catalogue_attestation_unverified') from None
    _require(isinstance(verified, dict) and verified.get('producer_attestation_verified') is True
             and verified.get('producer_run_verified') is True and verified.get('artifact_sha256') == digest,
             'catalogue_attestation_unverified')
    refreshed_artifact = get(f"{prefix}/artifacts/{artifact['id']}", {})
    _require(isinstance(refreshed_artifact, dict)
             and all(artifact.get(k) == refreshed_artifact.get(k) for k in ARTIFACT_FIELDS), 'metadata_changed')
    return report, digest, artifact


def _free_readiness(data, *, started, uploaded):
    report = free_router_review(data, started=started, uploaded=uploaded, roles=QUERIES)
    _time(report['observed_at'])
    return report


def verify_catalogue(get, download, authenticate, *, registry, repository, repository_id, run_id, now,
                     expected_attempt=None, expected_revision=None):
    """Provider metadata and native signature verification are separate evidence sources."""
    _context(repository, repository_id, now)
    _require(_id(run_id), 'invalid_selected_run')
    prefix = f'repos/{repository}/actions'
    run = get(f'{prefix}/runs/{run_id}', {})
    _run_identity(run)
    _require(run['id'] == run_id and run.get('status') == 'completed' and run.get('conclusion') == 'success',
             'producer_not_successful')
    _require((expected_attempt is None or _id(expected_attempt) and expected_attempt == run['run_attempt'])
             and (expected_revision is None or _sha(expected_revision) and expected_revision == run['head_sha']),
             'selected_run_changed')
    created, started, finished = (_time(run.get(k)) for k in ('created_at', 'run_started_at', 'updated_at'))
    _require(now - MAX_AGE <= created <= started <= finished <= now, 'stale_or_invalid_run')
    rows = _listing(get(f'{prefix}/runs/{run_id}/artifacts', {'per_page': 100, 'page': 1}), 'artifacts')
    for path, expected in PRODUCER_PINS.items():
        source = get(f'repos/{repository}/contents/{path}', {'ref': run['head_sha']})
        _require(isinstance(source, dict) and source.get('type') == 'file' and source.get('path') == path
                 and source.get('sha') == expected, 'unreviewed_producer')
    context = dict(repository=repository, repository_id=repository_id, run=run, rows=rows,
                   started=started, finished=finished)
    report, digest, artifact = _verified_archive(get, download, authenticate, **context,
        name='model-catalogue', member='model-catalogue.json',
        describe=lambda data, **window: _readiness(data, registry, **window))
    try:
        free, free_digest, free_artifact = _verified_archive(get, download, authenticate, **context,
            name='free-router-catalogue', member='free-router-catalogue.json', describe=_free_readiness)
        free = {**free, 'archive_sha256': free_digest, 'producer_attestation_verified': True,
                'producer_run_verified': True}
    except (ValueError, OSError, TypeError, RecursionError):
        # Preserve verified Hub evidence, but do not substitute unsigned or old free metadata.
        free_artifact = None
        free = {'status': 'held_unverified_free_catalogue', 'producer_attestation_verified': False,
                'producer_run_verified': False, 'quality_ranked': False, 'inference_authorized': False,
                'evaluation_authorized': False, 'promotion_authorized': False, 'write_authorized': False}
    refreshed = get(f'{prefix}/runs/{run_id}', {})
    _run_identity(refreshed)
    refreshed_artifact = get(f"{prefix}/artifacts/{artifact['id']}", {})
    _require(isinstance(refreshed_artifact, dict) and all(run.get(k) == refreshed.get(k) for k in RUN_FIELDS)
             and all(artifact.get(k) == refreshed_artifact.get(k) for k in ARTIFACT_FIELDS), 'metadata_changed')
    if free_artifact is not None:
        latest_free = get(f"{prefix}/artifacts/{free_artifact['id']}", {})
        _require(isinstance(latest_free, dict) and all(free_artifact.get(k) == latest_free.get(k)
                 for k in ARTIFACT_FIELDS), 'metadata_changed')
    return {'schema_version': 1, 'scope': 'signed_discovery_readiness', 'producer_run_id': run_id,
            'producer_run_attempt': run['run_attempt'], 'producer_revision': run['head_sha'],
            'archive_sha256': digest, 'producer_attestation_verified': True, 'producer_run_verified': True,
            'benchmark_executed': False, 'evaluation_authorized': False, 'admission_authorized': False,
            'promotion_authorized': False, 'write_authorized': False, 'free_router': free, **report}


def main(argv=None):
    from attested_evidence import authenticate_bytes
    from inventory_coverage import gh_get, gh_read

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repository', required=True)
    parser.add_argument('--repository-id', required=True, type=int)
    parser.add_argument('--run-id', default='')
    parser.add_argument('--expected-revision', default='')
    args = parser.parse_args(argv)
    now = datetime.now(timezone.utc).replace(microsecond=0)
    context = dict(repository=args.repository, repository_id=args.repository_id, now=now)
    try:
        _context(**context)
        _require(not (args.run_id and args.expected_revision), 'ambiguous_selection')
        attempt, revision = None, None
        if args.expected_revision:
            run_id, attempt, revision = select_push_run(gh_get, revision=args.expected_revision,
                                                        repository=args.repository, repository_id=args.repository_id)
            # Establish the cutoff after waiting for the independent producer.
            context['now'] = datetime.now(timezone.utc).replace(microsecond=0)
        elif args.run_id:
            _require(re.fullmatch(r'[1-9][0-9]{0,18}', args.run_id), 'invalid_selected_run')
            run_id = int(args.run_id)
        else:
            run_id, attempt, revision = select_monthly_run(gh_get, **context)
        registry = json.loads(Path('registry/model-roles.json').read_bytes(), object_pairs_hook=_unique, parse_constant=_nonfinite)
        report = verify_catalogue(gh_get, lambda path, limit: gh_read(path, {}, limit), authenticate_bytes,
                                  registry=registry, run_id=run_id, expected_attempt=attempt,
                                  expected_revision=revision, **context)
    except (ValueError, OSError, TypeError, RecursionError) as exc:
        report = {'schema_version': 1, 'reason': str(exc) if isinstance(exc, EvidenceError) else 'evidence_unavailable',
                  'producer_attestation_verified': False, 'evaluation_authorized': False,
                  'admission_authorized': False, 'promotion_authorized': False, 'write_authorized': False}
        print(json.dumps(report, sort_keys=True))
        return 2
    print(json.dumps(report, sort_keys=True, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
