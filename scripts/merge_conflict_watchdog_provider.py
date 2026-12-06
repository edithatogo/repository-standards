"""Bounded native-shaped GET acquisition for the synthetic independent watchdog.

The caller supplies a trusted read adapter and independently pinned expected
context. This module does not instantiate an API client, obtain credentials,
authenticate transport/heartbeats, or grant recovery or write authority.
"""

import base64
import binascii
import hashlib
from datetime import timedelta
import re
from urllib.parse import quote, urlencode

from merge_conflict_controller import ControllerError, require_repo
import merge_conflict_watchdog as health

MAX_RUNS = 100
MAX_JOBS = 100
MAX_WORKFLOW_BYTES = 128 * 1024
WINDOW = timedelta(hours=24)


def _require(condition, reason):
    if not condition:
        raise health.HealthHold(reason)


def _repo(value, expected, repository, branch, *, full=False):
    _require(type(value) is dict and health._integer(value.get('id'))
             and value['id'] == expected['repository_id']
             and value.get('full_name') == repository, 'repository_identity')
    if full:
        _require(value.get('default_branch') == branch
                 and value.get('archived') is False
                 and value.get('disabled') is False, 'repository_unavailable')
    return (value['id'], value['full_name'])


def _project_run(value, expected, repository, branch, path, start, observed):
    _require(type(value) is dict and health._integer(value.get('workflow_id'))
             and value['workflow_id'] == expected['workflow_id']
             and value.get('path') == path and value.get('head_branch') == branch
             and value.get('event') == expected['event']
             and health._hex(value.get('head_sha'), 40), 'run_identity')
    for key in ('repository', 'head_repository'):
        _repo(value.get(key), expected, repository, branch)
    run = {'id': value.get('id'), 'attempt': value.get('run_attempt'),
           'status': value.get('status'), 'conclusion': value.get('conclusion'),
           'updated_at': value.get('updated_at'), 'jobs': 0}
    updated = health._run(run, observed)
    created = health._time(value.get('created_at'))
    _require(start <= created <= updated, 'run_outside_inventory_window')
    return dict(run, created_at=value['created_at'], head_sha=value['head_sha'])


def _listing(value, project):
    _require(type(value) is dict and health._integer(value.get('total_count'), 1, MAX_RUNS)
             and type(value.get('workflow_runs')) is list
             and len(value['workflow_runs']) == value['total_count'], 'run_inventory_incomplete')
    rows = [project(row) for row in value['workflow_runs']]
    _require(len({row['id'] for row in rows}) == len(rows), 'duplicate_run')
    rows.sort(key=lambda row: row['created_at'])
    _require(len(rows) == 1 or rows[-2]['created_at'] != rows[-1]['created_at'],
             'latest_run_ambiguous')
    return rows


def _jobs(value, run):
    _require(type(value) is dict and health._integer(value.get('total_count'), 0, MAX_JOBS)
             and type(value.get('jobs')) is list
             and len(value['jobs']) == value['total_count'], 'job_inventory_incomplete')
    rows = []
    for job in value['jobs']:
        _require(type(job) is dict and health._integer(job.get('id'))
                 and health._integer(job.get('run_id'))
                 and health._integer(job.get('run_attempt'))
                 and job['run_id'] == run['id'] and job['run_attempt'] == run['attempt']
                 and job.get('head_sha') == run['head_sha']
                 and job.get('status') in (*health.PENDING, 'completed'),
                 'job_identity')
        _require(run['status'] != 'completed' or job['status'] == 'completed',
                 'job_run_status_mismatch')
        rows.append((job['id'], job['status']))
    _require(len({row[0] for row in rows}) == len(rows), 'duplicate_job')
    return sorted(rows)


def _workflow_bytes(value, path, expected):
    _require(type(value) is dict and value.get('type') == 'file'
             and value.get('path') == path and value.get('encoding') == 'base64'
             and health._integer(value.get('size'), 1, MAX_WORKFLOW_BYTES)
             and type(value.get('content')) is str
             and len(value['content']) <= 2 * MAX_WORKFLOW_BYTES
             and health._hex(value.get('sha'), 40), 'workflow_content_unavailable')
    raw = base64.b64decode(value['content'].replace('\n', ''), validate=True)
    blob = hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw,
                        usedforsecurity=False).hexdigest()
    _require(len(raw) == value['size'] and blob == value['sha']
             and hashlib.sha256(raw).hexdigest() == expected['workflow_sha256'],
             'workflow_pin_mismatch')


def observe_provider(*, get, expected, repository, workflow_path, observed_at,
                     trust, permission, watchdog,
                     heartbeat, scope):
    """Return at most one fixture observation, only after stable readback.

    The 24-hour creation window is bounded to one complete page; an empty,
    truncated or ambiguous inventory holds. It is not a full historical audit
    or a provider-side atomic snapshot. No head-SHA filter hides a newer run.
    """
    return _observe(get=get, expected=expected, repository=repository,
                    workflow_path=workflow_path, observed_at=observed_at,
                    trust=trust, permission=permission, health_state=watchdog,
                    heartbeat=heartbeat, scope=scope)


def _observe(*, get, expected, repository, workflow_path, observed_at,
             trust, permission, health_state, heartbeat, scope):
    report = {'schema_version': 1, 'scope': 'synthetic', 'disposition': 'hold',
              'reason': 'provider_unavailable', 'observation': None,
              'evidence_authenticated': False, 'provider_authenticated': False,
              'inference_authorized': False, 'execute_authorized': False,
              'write_authorized': False, 'merge_authorized': False}
    try:
        _require(scope == 'synthetic' and callable(get), 'unsupported_scope')
        health._identity(expected)
        repository = require_repo(repository)
        _require(type(workflow_path) is str and re.fullmatch(
            r'\.github/workflows/[A-Za-z0-9_-][A-Za-z0-9_.-]{0,100}\.ya?ml', workflow_path)
            is not None and '..' not in workflow_path, 'workflow_path_invalid')
        _require(trust == 'valid' and permission == 'allowed' and health_state == 'healthy',
                 'external_context_held')
        observed = health._time(observed_at)
        start = observed - WINDOW
        branch = expected['ref'][len('refs/heads/'):]
        root = '/repos/' + repository
        workflow = root + '/actions/workflows/' + str(expected['workflow_id'])
        ref = root + '/git/ref/heads/' + quote(branch, safe='/')
        listing = workflow + '/runs?' + urlencode({
            'branch': branch, 'event': expected['event'],
            'created': '>=' + start.strftime('%Y-%m-%dT%H:%M:%SZ'),
            'per_page': 100, 'page': 1})

        def context():
            _repo(get(root), expected, repository, branch, full=True)
            native = get(ref)
            _require(type(native) is dict and native.get('ref') == expected['ref']
                     and type(native.get('object')) is dict
                     and native['object'].get('type') == 'commit'
                     and native['object'].get('sha') == expected['revision'], 'ref_identity')
            native = get(workflow)
            _require(type(native) is dict and health._integer(native.get('id'))
                     and native['id'] == expected['workflow_id']
                     and native.get('path') == workflow_path
                     and native.get('state') == 'active', 'workflow_disabled_or_drifted')

        def project(row):
            return _project_run(row, expected, repository, branch, workflow_path, start, observed)

        context()
        _workflow_bytes(get(root + '/contents/' + workflow_path + '?ref=' + expected['revision']),
                        workflow_path, expected)
        rows = _listing(get(listing), project)
        latest = rows[-1]
        _require(latest['head_sha'] == expected['revision'], 'latest_run_revision_mismatch')
        run_path = root + '/actions/runs/' + str(latest['id'])
        jobs_path = run_path + '/attempts/' + str(latest['attempt']) + '/jobs?per_page=100&page=1'
        _require(project(get(run_path)) == latest, 'run_changed')
        jobs = _jobs(get(jobs_path), latest)
        _require(_jobs(get(jobs_path), latest) == jobs
                 and project(get(run_path)) == latest
                 and _listing(get(listing), project) == rows, 'readback_changed')
        context()
        run = {key: latest[key] for key in health.RUN_FIELDS}
        run['jobs'] = len(jobs)
        if heartbeat is not None:
            _require(run['conclusion'] == 'success'
                     and health._heartbeat(heartbeat, expected, run, observed,
                                             health._time(run['updated_at']), observed),
                     'heartbeat_unqualified')
        observation = {'identity': dict(expected), 'observed_at': observed_at,
                       'provider': 'available', 'administrative_state': 'enabled',
                       'trust': trust, 'permission': permission, 'watchdog': health_state,
                       'run': run, 'heartbeat': heartbeat}
        return dict(report, disposition='observed_fixture', reason='stable_bounded_readback',
                    observation=observation)
    except health.HealthHold as error:
        return dict(report, reason=str(error))
    except (ControllerError, OSError, TypeError, ValueError, KeyError, OverflowError,
            RecursionError, binascii.Error):
        return report
