#!/usr/bin/env python3
"""Read-only, scope-explicit estate evidence; only allowlisted aggregates are public.

API and disk errors are reduced to fixed reason codes. Detailed evidence stays in
an explicitly private file, not the public artifact directory or console output.
"""
from __future__ import annotations

import argparse
import base64
import binascii
import copy
import hashlib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from threading import Lock
from typing import Any

# The credential wrapper starts this trusted collector in Python isolated mode.
# Admit only its own reviewed sibling module, never the caller's working path.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from estate_registry_reconciliation import (
    classify_registry_reconciliation,
    validate_scope_classification,
)

API_ROOT = 'https://api.github.com'
PUBLIC_SCOPE = 'public_owned_including_forks_archived_disabled'
DEFAULT_SCOPE = 'credential_accessible_owned_including_forks_archived_disabled'
SHA = re.compile(r'^[0-9a-f]{40}$')
NAME = re.compile(r'^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$')
STATES = ('pass', 'fail', 'unknown', 'stale', 'not_applicable')
CONTROLS = ('protection', 'current_ci', 'schedule_history', 'exceptions', 'enforcement')
START = '<!-- estate-evidence-v1:start -->'
END = '<!-- estate-evidence-v1:end -->'
MAX_BYTES = 16 * 1024 * 1024
EVIDENCE_TTL = timedelta(hours=24)
RUN_TTL = timedelta(days=8)
SCHEDULE_GRACE = timedelta(hours=1)
MAX_WORKFLOW_BYTES = 256 * 1024
WORKFLOW_PATH = re.compile(r'^\.github/workflows/[^/\x00-\x1f]+\.ya?ml$')
SOURCE_REPOSITORY = 'edithatogo/repository-standards'


class EvidenceError(ValueError):
    """A fixed, non-sensitive reason code, never a remote error message."""


@dataclass
class Reply:
    status: int
    value: Any
    more: bool = False
    reason: str | None = None


@dataclass
class Collection:
    items: list[dict[str, Any]]
    complete: bool
    problems: list[str] = field(default_factory=list)


def positive_id(value: Any) -> bool:
    return type(value) is int and value > 0


def stamp(value: Any) -> datetime:
    if not isinstance(value, str):
        raise EvidenceError('invalid_timestamp')
    try:
        result = datetime.fromisoformat(value.replace('Z', '+00:00'))
    except ValueError:
        raise EvidenceError('invalid_timestamp') from None
    if result.tzinfo is None:
        raise EvidenceError('invalid_timestamp')
    return result.astimezone(UTC)


def canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def digest(value: Any) -> str:
    return hashlib.sha256(canonical(value)).hexdigest()


def sanitize_reply(status: int, value: Any, more: bool = False) -> Reply:
    if isinstance(value, dict) and value.get('errors'):
        return Reply(status, None, reason='api_errors')
    return Reply(status, value, more)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class API:
    """Bounded HTTPS requests; credentials never follow an off-origin redirect."""
    def __init__(self, token: str, max_requests: int = 12000, *, follow_renames: bool = True):
        self.follow_renames = follow_renames
        self._headers = {'Accept': 'application/vnd.github+json',
                         'X-GitHub-Api-Version': '2022-11-28',
                         'User-Agent': 'repository-standards-F01'}
        if token:
            self._headers['Authorization'] = 'Bearer ' + token
        self._opener = urllib.request.build_opener(NoRedirect())
        self._lock = Lock()
        self._rate_limit_hold = False
        self.max_requests = max_requests
        self.requests = 0

    def _hold_rate_limited_capture(self) -> None:
        with self._lock:
            self._rate_limit_hold = True

    def get(self, path: str) -> Reply:
        return self.request('GET', path)

    def request(self, method: str, path: str, payload: Any = None) -> Reply:
        if (not path.startswith('/') or path.startswith('//')
                or any(ord(char) < 32 for char in path) or method not in {'GET', 'PATCH'}):
            raise EvidenceError('unsafe_api_destination')
        data = None if payload is None else canonical(payload)
        headers = dict(self._headers)
        if data is not None:
            headers['Content-Type'] = 'application/json'
        for attempt in range(4):
            with self._lock:
                if self._rate_limit_hold:
                    return Reply(0, None, reason='rate_limited')
                if self.requests >= self.max_requests:
                    return Reply(0, None, reason='request_budget')
                self.requests += 1
            request = urllib.request.Request(API_ROOT + path, headers=headers, data=data, method=method)
            try:
                with self._opener.open(request, timeout=25) as response:
                    if response.headers.get('X-RateLimit-Remaining') == '0':
                        self._hold_rate_limited_capture()
                    raw = response.read(MAX_BYTES + 1)
                    if len(raw) > MAX_BYTES:
                        return Reply(0, None, reason='response_size_budget')
                    value = json.loads(raw) if raw else None
                    return sanitize_reply(response.status, value,
                                          'rel="next"' in response.headers.get('Link', ''))
            except urllib.error.HTTPError as error:
                status = error.code
                location = error.headers.get('Location', '')
                rate_limited = (status == 429 or error.headers.get('X-RateLimit-Remaining') == '0'
                                or (status == 403 and error.headers.get('Retry-After') is not None))
                # Preserve only the exact documented absence discriminator; no raw errors.
                value = None
                if status in {404, 409} or (status == 403 and not rate_limited):
                    try:
                        body = json.loads(error.read(4096))
                        message = body.get('message') if isinstance(body, dict) else None
                        if status == 403 and isinstance(message, str):
                            rate_limited = any(marker in message.casefold() for marker in
                                               ('secondary rate limit', 'api rate limit exceeded'))
                        if status in {404, 409} and isinstance(message, str) and message in {
                                'Branch not protected', 'Git Repository is empty.'}:
                            value = {'message': message}
                    except (ValueError, OSError):
                        pass
                if rate_limited:
                    self._hold_rate_limited_capture()
                error.close()
                if rate_limited:
                    return Reply(status, None, reason='rate_limited')
                if status in {301, 302, 307, 308}:
                    if not self.follow_renames:
                        return Reply(status, None, reason='public_identity_changed')
                    parsed = urllib.parse.urlsplit(location)
                    if (method != 'GET' or parsed.scheme != 'https' or parsed.netloc != 'api.github.com'
                            or not parsed.path.startswith('/') or parsed.fragment):
                        return Reply(status, None, reason='unsafe_redirect')
                    path = parsed.path + ('?' + parsed.query if parsed.query else '')
                    continue
                if status not in {500, 502, 503, 504}:
                    return Reply(status, value, reason=f'http_{status}')
                if attempt == 3:
                    return Reply(status, None, reason=f'http_{status}')
            except (ValueError, UnicodeError):
                return Reply(0, None, reason='invalid_json')
            except (OSError, urllib.error.URLError):
                if attempt == 3:
                    return Reply(0, None, reason='transport_unavailable')
            with self._lock:
                if self._rate_limit_hold:
                    return Reply(0, None, reason='rate_limited')
            time.sleep(min(2 ** attempt, 4))
        return Reply(0, None, reason='redirect_budget')


def pages(api: Any, path: str, key: str | None = None, max_pages: int = 100) -> Collection:
    """Detect truncated/malformed/changing pages; preserve uniquely observed IDs."""
    parts = urllib.parse.urlsplit(path)
    query = dict(urllib.parse.parse_qsl(parts.query))
    found: dict[int, dict[str, Any]] = {}
    total = None
    problems: list[str] = []
    for page in range(1, max_pages + 1):
        query.update(per_page='100', page=str(page))
        reply = api.get(parts.path + '?' + urllib.parse.urlencode(query))
        value = reply.value
        if reply.status != 200 or reply.reason or (isinstance(value, dict) and value.get('errors')):
            problems.append(reply.reason or (f'http_{reply.status}' if reply.status != 200 else 'api_errors'))
            break
        if key:
            if not isinstance(value, dict) or type(value.get('total_count')) is not int:
                problems.append('invalid_collection')
                break
            count = value['total_count']
            if count < 0 or (total is not None and count != total):
                problems.append('collection_changed')
                break
            total = count
            value = value.get(key)
        if not isinstance(value, list):
            problems.append('invalid_collection')
            break
        for item in value:
            if not isinstance(item, dict) or not positive_id(item.get('id')):
                problems.append('invalid_collection_item')
                continue
            if item['id'] in found:
                problems.append('duplicate_collection_identity')
            else:
                found[item['id']] = item
        if problems:
            break
        if not reply.more and len(value) < 100:
            if total is not None and len(found) != total:
                problems.append('total_count_mismatch')
            return Collection(list(found.values()), not problems, sorted(set(problems)))
        if page == max_pages:
            problems.append('page_budget')
    return Collection(list(found.values()), False, sorted(set(problems)))


def valid_repo(row: Any) -> bool:
    return (isinstance(row, dict) and positive_id(row.get('id'))
            and isinstance(row.get('full_name'), str) and bool(NAME.fullmatch(row['full_name']))
            and isinstance(row.get('owner'), dict) and isinstance(row['owner'].get('login'), str)
            and row['full_name'].split('/')[0].casefold() == row['owner']['login'].casefold()
            and all(type(row.get(k)) is bool for k in ('private', 'archived', 'disabled', 'fork'))
            and (row.get('default_branch') is None or isinstance(row['default_branch'], str)))


def inventory_identity(rows: list[dict[str, Any]]) -> list[Any]:
    return sorted((row['id'], row['full_name'].casefold(), row['private'], row['archived'],
                   row['disabled'], row['fork'], row.get('default_branch')) for row in rows)


def discover(api: Any, owner: str, *, public_owner_only: bool = False) -> dict[str, Any]:
    sources = [('/user/repos?affiliation=owner&visibility=all&sort=full_name&direction=asc',
                None, 'authenticated_owned'),
               ('/installation/repositories', 'repositories', 'installation_accessible_owned'),
               (f'/users/{urllib.parse.quote(owner, safe="")}/repos?type=owner&sort=full_name&direction=asc',
                None, 'public_only')]
    if public_owner_only:
        sources = [(sources[-1][0], None, 'public_owned')]
    first = None
    for path, key, source in sources:
        first = pages(api, path, key)
        if first.complete or first.items or source == 'public_only':
            break
    assert first is not None
    second = pages(api, path, key)
    problems = list(first.problems) + list(second.problems)
    valid_first, valid_second = [], []
    for target, collection in ((valid_first, first), (valid_second, second)):
        for row in collection.items:
            if not valid_repo(row):
                problems.append('invalid_repository_metadata')
            elif public_owner_only and (row['private'] is not False or row.get('visibility') != 'public'
                    or row['owner']['login'].casefold() != owner.casefold()
                    or row['full_name'].split('/')[1] in {'.', '..'}):
                problems.append('public_repository_scope_mismatch')
            elif row['owner']['login'].casefold() == owner.casefold():
                target.append(row)
    if inventory_identity(valid_first) != inventory_identity(valid_second):
        problems.append('inventory_changed')
    by_id = {row['id']: row for row in valid_first + valid_second}
    if not by_id:
        problems.append('empty_inventory')
    if source == 'public_only':
        problems.append('private_visibility_unverified')
    if public_owner_only:
        account = api.get('/users/' + urllib.parse.quote(owner, safe=''))
        user = account.value
        if (account.status != 200 or account.reason or not isinstance(user, dict)
                or not positive_id(user.get('id')) or user.get('login') != owner
                or type(user.get('public_repos')) is not int or user['public_repos'] != len(by_id)
                or any(row['owner'].get('id') != user['id'] for row in valid_first + valid_second)
                or len({row['full_name'].casefold() for row in by_id.values()}) != len(by_id)):
            problems.append('public_owner_inventory_mismatch')
    return {'source': source, 'complete': first.complete and second.complete and not problems,
            'problems': sorted(set(problems)), 'unobservable_owned_total': None,
            'repositories': sorted(by_id.values(), key=lambda row: row['id'])}


def reconcile(api: Any, registry: list[dict[str, Any]], rows: list[dict[str, Any]],
              owner: str, now: datetime, *, public_owner_only: bool = False) -> dict[str, Any]:
    by_id = {row['id']: row for row in rows}
    by_name = {row['full_name'].casefold(): row for row in rows}
    matched: set[int] = set()
    seen_names: set[str] = set()
    seen_ids: set[int] = set()
    unavailable = []
    renamed = duplicates = 0
    entries: dict[int, dict[str, Any]] = {}
    for entry in registry:
        name = entry.get('repository', '')
        if public_owner_only and not (
                isinstance(name, str) and name.casefold() in by_name
                or positive_id(entry.get('repository_id')) and entry['repository_id'] in by_id):
            continue
        if not isinstance(name, str) or not NAME.fullmatch(name):
            raise EvidenceError('invalid_registry_name')
        folded = name.casefold()
        if folded in seen_names:
            duplicates += 1
            continue
        seen_names.add(folded)
        repo_id = entry.get('repository_id')
        if positive_id(repo_id):
            if repo_id in seen_ids:
                duplicates += 1
                continue
            seen_ids.add(repo_id)
        row = by_id.get(repo_id) if positive_id(repo_id) else by_name.get(folded)
        reason = 'identity_unavailable'
        if row is None and not public_owner_only:
            reply = api.get('/repos/' + name)
            if reply.status == 200 and valid_repo(reply.value):
                resolved = reply.value
                row = by_id.get(resolved['id'])
                if positive_id(repo_id) and resolved['id'] != repo_id:
                    row = None
                    reason = 'repository_identity_changed'
                elif resolved['owner']['login'].casefold() != owner.casefold():
                    reason = 'ownership_changed'
                elif row is None:
                    reason = 'not_in_discovery_snapshot'
        if row is None:
            unavailable.append({'repository': name, 'repository_id': repo_id,
                                'state': 'unknown', 'reason': reason})
            continue
        if row['id'] in matched:
            duplicates += 1
            continue
        matched.add(row['id'])
        entries[row['id']] = entry
        renamed += row['full_name'].casefold() != folded
    created = 0
    for row in rows:
        try:
            created += stamp('2026-11-10T08:09:07Z') < stamp(row.get('created_at')) <= now
        except EvidenceError:
            pass
    return {'counts': {'matched': len(matched), 'renamed': renamed,
                       'unregistered': len(by_id.keys() - matched),
                       'known_unavailable': len(unavailable), 'duplicate_registry_entries': duplicates,
                       'new_since_privacy_baseline': created},
            'unavailable': unavailable, 'entries': entries}


def observation(state: str, level: str, now: datetime, reason: str,
                source_sha: str | None = None, run_id: int | None = None,
                evidence_at: str | None = None, details: Any = None) -> dict[str, Any]:
    return {'state': state, 'level': level, 'reason': reason, 'observed_at': now.isoformat(),
            'source_sha': source_sha, 'run_id': run_id, 'evidence_at': evidence_at,
            'details': {} if details is None else details}


def run_observation(item: Any, now: datetime, expected_sha: str | None = None) -> dict[str, Any]:
    if not isinstance(item, dict):
        return observation('unknown', 'observed', now, 'no_run_evidence')
    sha, run_id = item.get('head_sha'), item.get('id')
    if not isinstance(sha, str) or not SHA.fullmatch(sha) or not positive_id(run_id):
        return observation('unknown', 'observed', now, 'invalid_run_identity')
    details = {'status': item.get('status'), 'conclusion': item.get('conclusion')}
    base = dict(source_sha=sha, run_id=run_id, details=details)
    if expected_sha is not None and sha != expected_sha:
        return observation('unknown', 'observed', now, 'commit_mismatch', **base)
    if item.get('status') != 'completed':
        return observation('unknown', 'observed', now, 'run_not_completed', **base)
    try:
        when = stamp(item.get('updated_at'))
    except EvidenceError:
        return observation('unknown', 'observed', now, 'invalid_run_timestamp', **base)
    base['evidence_at'] = when.isoformat()
    if when > now + timedelta(minutes=5):
        return observation('unknown', 'observed', now, 'future_run_timestamp', **base)
    if now - when > RUN_TTL:
        return observation('stale', 'observed', now, 'run_evidence_expired', **base)
    conclusion = item.get('conclusion')
    if conclusion == 'success':
        return observation('pass', 'executed', now, 'observed_run_success', **base)
    if conclusion in {'failure', 'timed_out', 'action_required', 'startup_failure'}:
        return observation('fail', 'observed', now, 'run_failed', **base)
    return observation('unknown', 'observed', now, 'run_not_successful', **base)


def cron_fields(expression: str) -> tuple[set[int], ...]:
    """Bounded UTC cron subset; ambiguous day-of-month/day-of-week stays unknown."""
    if not isinstance(expression, str) or len(expression) > 256:
        raise EvidenceError('unsupported_schedule_cron')
    fields = expression.upper().split()
    if len(fields) != 5 or (fields[2] != '*' and fields[4] != '*'):
        raise EvidenceError('unsupported_schedule_cron')
    limits = ((0, 59), (0, 23), (1, 31), (1, 12), (0, 7))
    names = ({}, {}, {}, dict(zip(('JAN', 'FEB', 'MAR', 'APR', 'MAY', 'JUN',
        'JUL', 'AUG', 'SEP', 'OCT', 'NOV', 'DEC'), range(1, 13))),
        dict(zip(('SUN', 'MON', 'TUE', 'WED', 'THU', 'FRI', 'SAT'), range(7))))
    result = []
    for cron_field, (low, high), aliases in zip(fields, limits, names):
        if not re.fullmatch(r'[A-Z0-9*,/\-]+', cron_field):
            raise EvidenceError('unsupported_schedule_cron')

        def number(value):
            if value in aliases:
                return aliases[value]
            if value.isdecimal() and len(value) <= 2 and low <= int(value) <= high:
                return int(value)
            raise EvidenceError('unsupported_schedule_cron')

        values = set()
        for part in cron_field.split(','):
            interval, separator, step_text = part.partition('/')
            if separator and (not step_text.isdecimal() or len(step_text) > 2 or
                              not 1 <= int(step_text) <= high - low + 1):
                raise EvidenceError('unsupported_schedule_cron')
            step = int(step_text) if separator else 1
            if interval == '*':
                start, end = low, high
            elif '-' in interval:
                start_text, end_text = interval.split('-', 1)
                start, end = number(start_text), number(end_text)
            elif not separator:
                start = end = number(interval)
            else:
                raise EvidenceError('unsupported_schedule_cron')
            if start > end:
                raise EvidenceError('unsupported_schedule_cron')
            values.update(range(start, end + 1, step))
        result.append(values)
    result[4] = {day % 7 for day in result[4]}
    return tuple(result)


def next_schedule_at(crons: list[str], after: datetime) -> datetime:
    """Next configured opportunity, never a count of allegedly missed runs."""
    if not isinstance(crons, list) or not 1 <= len(crons) <= 32:
        raise EvidenceError('invalid_schedule_configuration')
    parsed = [cron_fields(cron) for cron in crons]
    day = after.replace(hour=0, minute=0, second=0, microsecond=0)
    try:
        for offset in range(367):
            current = day + timedelta(days=offset)
            candidates = []
            for minutes, hours, days, months, weekdays in parsed:
                if current.month not in months or current.day not in days or (current.weekday() + 1) % 7 not in weekdays:
                    continue
                found = None
                for hour in sorted(hours):
                    for minute in sorted(minutes):
                        candidate = current.replace(hour=hour, minute=minute)
                        if candidate > after:
                            found = candidate
                            break
                    if found is not None:
                        break
                if found is not None:
                    candidates.append(found)
            if candidates:
                return min(candidates)
    except OverflowError:
        pass
    raise EvidenceError('schedule_horizon_unresolved')


def workflow_document(raw: bytes) -> dict[str, Any]:
    """Parse data only, rejecting aliases/tags/duplicate keys and bounded by size/depth."""
    try:
        import yaml
    except ImportError:
        raise EvidenceError('yaml_parser_unavailable') from None
    if not isinstance(raw, bytes) or not 0 < len(raw) <= MAX_WORKFLOW_BYTES:
        raise EvidenceError('workflow_source_size')

    class Loader(yaml.BaseLoader):
        pass

    def mapping(loader, node):
        value = {}
        for key, item in node.value:
            if not isinstance(key, yaml.ScalarNode) or key.value == '<<' or key.value in value:
                raise EvidenceError('ambiguous_workflow_yaml')
            value[key.value] = loader.construct_object(item)
        return value

    Loader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, mapping)
    try:
        text = raw.decode('utf-8')
        depth = 0
        for count, event in enumerate(yaml.parse(text, Loader=Loader), 1):
            if (count > 20_000 or getattr(event, 'anchor', None) is not None
                    or getattr(event, 'tag', None) is not None or isinstance(event, yaml.events.AliasEvent)):
                raise EvidenceError('unsupported_workflow_yaml')
            if isinstance(event, yaml.events.DocumentStartEvent) and (event.version or event.tags):
                raise EvidenceError('unsupported_workflow_yaml')
            if isinstance(event, (yaml.events.MappingStartEvent, yaml.events.SequenceStartEvent)):
                depth += 1
            elif isinstance(event, (yaml.events.MappingEndEvent, yaml.events.SequenceEndEvent)):
                depth -= 1
            if depth > 40:
                raise EvidenceError('workflow_yaml_depth_budget')
        document = yaml.load(text, Loader=Loader)
    except (UnicodeError, yaml.YAMLError, RecursionError):
        raise EvidenceError('invalid_workflow_yaml') from None
    if not isinstance(document, dict):
        raise EvidenceError('invalid_workflow_triggers')
    return document


def workflow_crons(raw: bytes) -> list[str]:
    triggers = workflow_document(raw).get('on')
    if isinstance(triggers, str) and triggers and triggers != 'schedule':
        return []
    if (isinstance(triggers, list) and triggers and all(isinstance(item, str) and item for item in triggers)
            and 'schedule' not in triggers):
        return []
    if not isinstance(triggers, dict) or not triggers:
        raise EvidenceError('invalid_workflow_triggers')
    if 'schedule' not in triggers:
        return []
    schedules = triggers['schedule']
    if (not isinstance(schedules, list) or not 1 <= len(schedules) <= 32
            or any(not isinstance(item, dict) or set(item) != {'cron'} for item in schedules)):
        raise EvidenceError('invalid_schedule_configuration')
    crons = [item['cron'] for item in schedules]
    for cron in crons:
        cron_fields(cron)
    return crons


def workflow_tree_entry(api: Any, root: str, path: str, sha: str, cache: dict[str, Any]) -> dict[str, Any]:
    """Witness the regular file entry, since Contents can dereference symlinks."""
    if sha not in cache:
        if len(cache) >= 128:
            raise EvidenceError('workflow_source_commit_budget')
        try:
            tree_sha = sha
            for component in ('.github', 'workflows', None):
                reply = api.get(root + '/git/trees/' + tree_sha)
                value = reply.value
                if (reply.status != 200 or reply.reason or reply.more or not isinstance(value, dict)
                        or value.get('truncated') is not False or not isinstance(value.get('tree'), list)
                        or len(value['tree']) > 10_000 or not isinstance(value.get('sha'), str)
                        or not SHA.fullmatch(value['sha']) or (component != '.github' and value['sha'] != tree_sha)):
                    raise EvidenceError('workflow_tree_unavailable')
                entries = {}
                for item in value['tree']:
                    name = item.get('path') if isinstance(item, dict) else None
                    if not isinstance(name, str) or not name or len(name) > 512 or '/' in name or name in entries:
                        raise EvidenceError('workflow_tree_ambiguous')
                    entries[name] = item
                if component is None:
                    cache[sha] = entries
                    break
                entry = entries.get(component, {})
                if (entry.get('type') != 'tree' or entry.get('mode') != '040000'
                        or not isinstance(entry.get('sha'), str) or not SHA.fullmatch(entry['sha'])):
                    raise EvidenceError('workflow_tree_path_unverified')
                tree_sha = entry['sha']
        except EvidenceError as exc:
            cache[sha] = str(exc)
    witness = cache[sha]
    if isinstance(witness, str):
        raise EvidenceError(witness)
    entry = witness.get(path.rsplit('/', 1)[1], {})
    if (entry.get('type') != 'blob' or entry.get('mode') not in ('100644', '100755')
            or not isinstance(entry.get('sha'), str) or not SHA.fullmatch(entry['sha'])):
        raise EvidenceError('workflow_tree_entry_unverified')
    return entry


def workflow_source(api: Any, root: str, path: str, sha: str,
                    cache: dict[str, Any]) -> tuple[bytes, str, str]:
    if not isinstance(path, str) or len(path) > 512 or not WORKFLOW_PATH.fullmatch(path):
        raise EvidenceError('unsupported_workflow_path')
    expected = workflow_tree_entry(api, root, path, sha, cache)
    reply = api.get(root + '/contents/' + urllib.parse.quote(path, safe='/') + '?ref=' + sha)
    value = reply.value
    if reply.status != 200 or reply.reason or not isinstance(value, dict):
        raise EvidenceError('workflow_source_unavailable')
    blob, content = value.get('sha'), value.get('content')
    if (value.get('type') != 'file' or value.get('path') != path or value.get('encoding') != 'base64'
            or 'target' in value or 'submodule_git_url' in value or not isinstance(blob, str)
            or not SHA.fullmatch(blob) or not isinstance(content, str) or len(content) > 2 * MAX_WORKFLOW_BYTES
            or type(value.get('size')) is not int or not 0 < value['size'] <= MAX_WORKFLOW_BYTES):
        raise EvidenceError('unverified_workflow_source')
    try:
        raw = base64.b64decode(''.join(content.splitlines()), validate=True)
    except (ValueError, binascii.Error):
        raise EvidenceError('unverified_workflow_source') from None
    actual = hashlib.sha1(b'blob ' + str(len(raw)).encode('ascii') + b'\0' + raw,
                          usedforsecurity=False).hexdigest()
    if len(raw) != value['size'] or actual != blob or blob != expected['sha']:
        raise EvidenceError('unverified_workflow_source')
    return raw, blob, expected['mode']


def latest_schedule(items: Any, now: datetime, workflow_id: int, branch: str,
                    crons: list[str]) -> dict[str, Any]:
    if not isinstance(items, list) or not items:
        return observation('unknown', 'observed', now, 'no_schedule_execution_evidence')
    try:
        if any(not isinstance(item, dict) or not positive_id(item.get('id')) for item in items):
            raise EvidenceError('invalid_run_identity')
        latest = max(items, key=lambda item: (stamp(item.get('created_at')), item['id']))
    except EvidenceError:
        return observation('unknown', 'observed', now, 'invalid_schedule_history')
    if latest.get('workflow_id') != workflow_id or latest.get('head_branch') != branch or latest.get('event') != 'schedule':
        return observation('unknown', 'observed', now, 'schedule_scope_mismatch')
    result = run_observation(latest, now)
    try:
        created = stamp(latest.get('created_at'))
        if created > now + timedelta(minutes=5) or (result['evidence_at'] and created > stamp(result['evidence_at'])):
            raise EvidenceError('invalid_schedule_timestamp')
        due = next_schedule_at(crons, created)
        deadline = min(created + RUN_TTL, due + SCHEDULE_GRACE)
    except EvidenceError as exc:
        result.update(state='unknown', level='observed', reason=str(exc))
        return result
    result['details'].update(run_created_at=created.isoformat(), next_schedule_at=due.isoformat(),
                             fresh_until=deadline.isoformat(), schedule_grace_seconds=int(SCHEDULE_GRACE.total_seconds()))
    if now >= deadline and result['reason'] in {'run_not_completed', 'observed_run_success', 'run_failed',
                                              'run_not_successful', 'run_evidence_expired'}:
        result.update(state='stale', level='observed', reason='schedule_evidence_expired')
    return result


def schedule_observation(api: Any, root: str, workflow: dict[str, Any], sha: str,
                         branch: str, now: datetime, source_cache: dict[str, Any]) -> dict[str, Any]:
    details = {'workflow_id': workflow['id'], 'configuration_sha': sha}
    try:
        path = workflow.get('path')
        raw, blob, mode = workflow_source(api, root, path, sha, source_cache)
        details.update(workflow_path=path, workflow_blob_sha=blob, workflow_file_mode=mode)
        crons = workflow_crons(raw)
        details.update(schedule_expected=bool(crons), schedule_crons=crons)
        if not crons:
            return observation('not_applicable', 'configured', now, 'no_schedule_configured', sha, details=details)
        next_schedule_at(crons, now)  # Unsupported or out-of-horizon calendars remain unknown.
        state = workflow.get('state')
        if state in {'disabled_manually', 'disabled_inactivity', 'disabled_fork'}:
            details['workflow_state'] = state
            return observation('fail', 'configured', now, 'configured_schedule_disabled', sha, details=details)
        if state != 'active':
            raise EvidenceError('workflow_state_unavailable')
        details['workflow_state'] = state
    except EvidenceError as exc:
        return observation('unknown', 'observed', now, str(exc), sha, details=details)
    query = urllib.parse.urlencode({'event': 'schedule', 'branch': branch, 'per_page': 1})
    reply = api.get(root + f'/actions/workflows/{workflow["id"]}/runs?' + query)
    payload = reply.value
    if (reply.status != 200 or reply.reason or not isinstance(payload, dict)
            or type(payload.get('total_count')) is not int or payload['total_count'] < 0
            or not isinstance(payload.get('workflow_runs'), list) or len(payload['workflow_runs']) > 1
            or bool(payload['workflow_runs']) != bool(payload['total_count'])):
        result = observation('unknown', 'observed', now, 'schedule_api_unavailable')
    else:
        result = latest_schedule(payload['workflow_runs'], now, workflow['id'], branch, crons)
    result['details'].update(details)
    if result['source_sha']:
        try:
            run_blob = (blob if result['source_sha'] == sha else
                        workflow_source(api, root, path, result['source_sha'], source_cache)[1])
            result['details']['run_workflow_blob_sha'] = run_blob
            if run_blob != blob:
                raise EvidenceError('workflow_definition_changed_since_run')
        except EvidenceError as exc:
            result.update(state='unknown', level='observed', reason=str(exc))
    return result


def protection_observation(rules: Collection, protection: Reply, now: datetime, sha: str) -> dict[str, Any]:
    active = [row['id'] for row in rules.items if row.get('enforcement') == 'active']
    details = {'active_ruleset_ids': active, 'rulesets_complete': rules.complete,
               'branch_protection_status': protection.status}
    if active or (protection.status == 200 and isinstance(protection.value, dict)
                  and any(key in protection.value for key in
                          ('required_status_checks', 'required_pull_request_reviews', 'enforce_admins', 'restrictions'))):
        return observation('pass', 'configured', now, 'configuration_not_enforcement', sha, details=details)
    if (rules.complete and protection.status == 404 and isinstance(protection.value, dict)
            and protection.value.get('message') == 'Branch not protected'):
        return observation('fail', 'observed', now, 'protection_observed_absent', sha, details=details)
    return observation('unknown', 'observed', now, 'protection_unavailable', sha, details=details)


def exception_observation(entries: Any, now: datetime) -> dict[str, Any]:
    active = expired = invalid = 0
    expirations = []
    if not isinstance(entries, list):
        entries = [None]
    for entry in entries:
        try:
            if not isinstance(entry, dict) or not isinstance(entry.get('control'), str):
                raise ValueError
            review = date.fromisoformat(entry['review_after'])
            if review < now.date():
                expired += 1
            else:
                expiry = datetime.combine(review + timedelta(days=1), datetime.min.time(), UTC)
                expirations.append(expiry)
                active += 1
        except (KeyError, TypeError, ValueError, OverflowError):
            invalid += 1
    return observation('fail' if expired or invalid else 'pass', 'observed', now,
                       'exception_dates_checked', details={'active': active, 'expired': expired, 'invalid': invalid,
                       'next_expiry': min(expirations).isoformat() if expirations else None})


def combine(items: list[dict[str, Any]], now: datetime, reason: str, sha: str | None = None) -> dict[str, Any]:
    states = {item['state'] for item in items if item['state'] != 'not_applicable'}
    state = next((x for x in ('fail', 'unknown', 'stale') if x in states),
                 'pass' if states == {'pass'} else 'not_applicable' if items and not states else 'unknown')
    return observation(state, 'executed' if state == 'pass' else 'observed', now, reason,
                       sha, details={'observations': items})


def required_sources(api: Any, root: str, branch: str, sha: str, protection: Reply,
                     public: bool) -> dict[str, set[int]] | None:
    """Combine classic and effective requirements. Empty app sets allow any source."""
    ref = urllib.parse.quote(branch, safe='')
    classic = protection.value
    if (public and protection.status in (403, 404)
            and protection.reason in (None, f'http_{protection.status}')):
        # The detailed protection endpoint may require administration access.
        # Use only the public branch summary for visible check names and apps.
        summary = api.get(root + '/branches/' + ref)
        value = summary.value
        if (summary.status != 200 or summary.reason or summary.more or not isinstance(value, dict)
                or value.get('errors') or type(value.get('protected')) is not bool
                or value.get('name') != branch or not isinstance(value.get('commit'), dict)
                or value['commit'].get('sha') != sha):
            return None
        classic = value.get('protection')
        if value['protected'] and not classic:
            return None
    elif protection.status != 200 or protection.reason or protection.more or not classic:
        return None
    if (not isinstance(classic, dict) or classic.get('errors')
            or (classic and not classic.keys() & {'required_status_checks', 'required_pull_request_reviews',
                                                  'enforce_admins', 'restrictions'})):
        return None

    required: dict[str, set[int]] = {}

    def add(context: Any, app: Any = None) -> bool:
        if (not isinstance(context, str) or not context.strip() or not context.isprintable()
                or (app is not None and not positive_id(app) and not (type(app) is int and app == -1))):
            return False
        apps = required.setdefault(context, set())
        if positive_id(app):
            apps.add(app)
        return True

    settings = classic.get('required_status_checks')
    if settings is not None:
        if not isinstance(settings, dict) or not settings.keys() & {'checks', 'contexts'}:
            return None
        contexts, checks = settings.get('contexts', []), settings.get('checks', [])
        if (not isinstance(contexts, list) or not isinstance(checks, list)
                or not all(add(name) for name in contexts)
                or not all(isinstance(item, dict) and 'integration_id' not in item
                           and add(item.get('context'), item.get('app_id'))
                           for item in checks)):
            return None
        if 'contexts' in settings and 'checks' in settings and set(contexts) != {c['context'] for c in checks}:
            return None
    if public:
        # Rule entries have no unique object ID. One bounded page only.
        reply = api.get(root + '/rules/branches/' + ref + '?per_page=100')
        if (reply.status != 200 or reply.reason or reply.more or not isinstance(reply.value, list)
                or len(reply.value) >= 100):
            return None
        for rule in reply.value:
            if (not isinstance(rule, dict) or not isinstance(rule.get('type'), str)
                    or not rule['type'].strip() or rule.get('errors')):
                return None
            if rule['type'] != 'required_status_checks':
                continue
            params = rule.get('parameters')
            checks = params.get('required_status_checks') if isinstance(params, dict) else None
            if (not isinstance(checks, list) or not checks
                    or not all(isinstance(item, dict) and 'app_id' not in item
                               and add(item.get('context'), item.get('integration_id'))
                               for item in checks)):
                return None
    return required


def check_observation(checks: Collection, statuses: Collection, now: datetime,
                      sha: str, required: list[str] | dict[str, set[int]] | None) -> dict[str, Any]:
    if not checks.complete or not statuses.complete:
        return observation('unknown', 'observed', now, 'partial_check_collection', sha)
    sources: dict[str, list[int | None]] = {}
    observations = []
    # filter=latest can still return separate check suites with the same name
    # and App. A larger ID in another suite does not supersede a failing check.
    for check in sorted(checks.items, key=lambda row: row['id']):
        name, app = check.get('name'), check.get('app')
        if (not isinstance(name, str) or not name.strip() or not isinstance(app, dict)
                or not isinstance(check.get('status'), str)
                or (check.get('conclusion') is not None and not isinstance(check['conclusion'], str))
                or not positive_id(app.get('id'))):
            observations.append(observation('unknown', 'observed', now, 'invalid_check_metadata', sha))
            continue
        sources.setdefault(name, []).append(app['id'])
        normal = dict(check, updated_at=check.get('completed_at'))
        observations.append(run_observation(normal, now, sha))

    # The statuses endpoint returns history. Only its latest update per
    # context is current, and it conveys no verified GitHub App identity.
    latest: dict[str, tuple[datetime, int, dict[str, Any]]] = {}
    for status in statuses.items:
        name = status.get('context')
        if (not isinstance(name, str) or not name.strip() or not positive_id(status.get('id'))
                or not isinstance(status.get('state'), str)
                or status.get('sha', sha) != sha or status.get('head_sha', sha) != sha):
            observations.append(observation('unknown', 'observed', now, 'invalid_status_metadata', sha))
            continue
        try:
            updated = stamp(status.get('updated_at'))
        except (EvidenceError, OverflowError):
            observations.append(observation('unknown', 'observed', now, 'invalid_status_metadata', sha))
            continue
        if name not in latest or (updated, status['id']) > latest[name][:2]:
            latest[name] = (updated, status['id'], status)
    for name, (_, _, item) in sorted(latest.items()):
        sources.setdefault(name, []).append(None)
        normal = dict(item, head_sha=sha, status='queued' if item.get('state') == 'pending' else 'completed',
                      conclusion={'success': 'success', 'failure': 'failure', 'error': 'failure'}.get(item.get('state')))
        observations.append(run_observation(normal, now, sha))

    problems = set()
    if required is None:
        problems.add('required_checks_unavailable')
    else:
        if isinstance(required, list):
            required = {name: set() for name in required}
        for name, apps in required.items():
            seen = sources.get(name, [])
            if not seen or not apps.issubset(seen):
                problems.add('required_context_missing')
            elif len(seen) != (len(apps) or 1):
                problems.add('required_context_ambiguous')
    for problem in sorted(problems):
        observations.append(observation('unknown', 'observed', now, problem, sha))
    return combine(observations, now, 'observed_checks_only_not_enforcement', sha)


def empty_row(repo: dict[str, Any], now: datetime) -> dict[str, Any]:
    fields = ('id', 'full_name', 'private', 'fork', 'archived', 'disabled', 'default_branch', 'created_at')
    return {'repository': {key: repo.get(key) for key in fields}, 'source_sha': None,
            'head_stable': None, 'empty': None, 'risk': 'unclassified',
            'observations': {key: observation('unknown', 'observed', now, 'not_observed') for key in CONTROLS}}


def collect_repo(api: Any, repo: dict[str, Any], entry: dict[str, Any], now: datetime) -> dict[str, Any]:
    row = empty_row(repo, now)
    risk = entry.get('supply_chain_profile')
    if risk in {'baseline', 'published', 'high_risk'}:
        row['risk'] = risk
    if 'exceptions' in entry:
        row['observations']['exceptions'] = exception_observation(entry['exceptions'], now)
    else:
        row['observations']['exceptions'] = observation('unknown', 'observed', now, 'exception_registry_unavailable')
    if repo['archived'] or repo['disabled']:
        for key in ('current_ci', 'schedule_history'):
            row['observations'][key] = observation('not_applicable', 'observed', now, 'inactive_repository')
        return row
    branch = repo.get('default_branch')
    if not isinstance(branch, str) or not branch:
        return row
    root = '/repos/' + repo['full_name']
    ref_path = root + '/git/ref/heads/' + urllib.parse.quote(branch, safe='')
    first = api.get(ref_path)
    if first.status == 409 and isinstance(first.value, dict) and first.value.get('message') == 'Git Repository is empty.':
        row['empty'] = True
        for key in ('current_ci', 'schedule_history'):
            row['observations'][key] = observation('not_applicable', 'observed', now, 'empty_repository')
        return row
    value = first.value
    sha = value.get('object', {}).get('sha') if isinstance(value, dict) else None
    if first.status != 200 or not isinstance(sha, str) or not SHA.fullmatch(sha):
        return row
    row['source_sha'], row['empty'] = sha, False
    rules = pages(api, root + '/rulesets?includes_parents=true')
    protection = api.get(root + '/branches/' + urllib.parse.quote(branch, safe='') + '/protection')
    row['observations']['protection'] = protection_observation(rules, protection, now, sha)
    checks = pages(api, root + f'/commits/{sha}/check-runs?filter=latest', 'check_runs')
    statuses = pages(api, root + f'/commits/{sha}/statuses')
    workflows = pages(api, root + '/actions/workflows', 'workflows', max_pages=20)
    source_cache: dict[str, Any] = {}
    scheduled = [schedule_observation(api, root, workflow, sha, branch, now, source_cache) for workflow in workflows.items]
    if not workflows.complete:
        scheduled.append(observation('unknown', 'observed', now, 'workflow_list_incomplete'))
    row['observations']['schedule_history'] = combine(scheduled, now, 'schedule_configuration_and_history', sha)
    required = required_sources(api, root, branch, sha, protection, repo['private'] is False)
    row['observations']['current_ci'] = check_observation(checks, statuses, now, sha, required)
    last = api.get(ref_path)
    last_sha = last.value.get('object', {}).get('sha') if isinstance(last.value, dict) else None
    row['head_stable'] = last.status == 200 and last_sha == sha
    if not row['head_stable']:
        for key in ('current_ci', 'protection', 'schedule_history'):
            row['observations'][key] = observation('unknown', 'observed', now, 'head_changed_or_unreadable', sha)
    return row


def snapshot_deadline(rows: list[dict[str, Any]], generated: datetime, now: datetime) -> datetime:
    """Bound surviving claims by their original clocks, never by collection end."""
    expirations = [generated + EVIDENCE_TTL]
    for row in rows:
        exceptions = row['observations']['exceptions']
        expiry = exceptions['details'].get('next_expiry')
        if expiry:
            deadline = stamp(expiry)
            if now < deadline or exceptions['state'] == 'pass':
                expirations.append(deadline)
        for key in ('current_ci', 'schedule_history'):
            for item in row['observations'][key]['details'].get('observations', []):
                if item['state'] == 'pass':
                    expirations.append(stamp(item['details']['fresh_until']) if key == 'schedule_history'
                                       else stamp(item['evidence_at']) + RUN_TTL)
    return min(expirations)


def make_snapshot(rows: list[dict[str, Any]], discovery: dict[str, Any], reconciliation: dict[str, Any],
                  now: datetime, source_sha: str, run_id: int, baselines: list[dict[str, Any]]) -> dict[str, Any]:
    private_reconciliation = {key: reconciliation[key] for key in
                              ('counts', 'unavailable', 'scope_classification', 'identity_bindings')
                              if key in reconciliation}
    if 'scope_classification' in reconciliation and 'entries' in reconciliation:
        private_reconciliation['identity_bindings'] = [
            {'repository_id': repo_id, 'binding': 'stable_id' if positive_id(entry.get('repository_id'))
             else 'name_or_alias'} for repo_id, entry in sorted(reconciliation['entries'].items())]
    return {'schema_version': 1, 'generated_at': now.isoformat(),
            'expires_at': snapshot_deadline(rows, now, now).isoformat(), 'source_repository': SOURCE_REPOSITORY,
            'source_sha': source_sha, 'source_run_id': run_id, 'python_version': sys.version.split()[0],
            'scope': PUBLIC_SCOPE if discovery['source'] == 'public_owned' else DEFAULT_SCOPE,
            'discovery': {key: discovery[key] for key in ('source', 'complete', 'problems', 'unobservable_owned_total')},
            'reconciliation': private_reconciliation,
            'baselines': baselines, 'repositories': sorted(rows, key=lambda row: row['repository']['id']),
            'input_hashes': {}, 'assurance': 'not_certified'}


def snapshot_registry_scope(snapshot: dict[str, Any]) -> dict[str, Any] | None:
    """Validate the optional v1 extension against its original observation totals."""
    scope = snapshot['reconciliation'].get('scope_classification')
    if 'scope_classification' not in snapshot['reconciliation']:
        if 'identity_bindings' in snapshot['reconciliation']:
            raise EvidenceError('invalid_registry_scope')
        return None
    rows = snapshot['repositories']
    counts = snapshot['reconciliation']['counts']
    try:
        validate_scope_classification(
            scope, observed_total=len(rows),
            eligible_total=sum(not any(row['repository'][key] for key in
                                       ('archived', 'disabled', 'fork')) for row in rows),
            matched_total=counts['matched'], unregistered_total=counts['unregistered'],
            private_total=sum(row['repository']['private'] for row in rows),
            discovery_complete=snapshot['discovery']['complete'],
            known_unavailable=counts['known_unavailable'],
            duplicate_registry_entries=counts['duplicate_registry_entries'])
        metadata = {row['repository']['id']: row['repository'] for row in rows}
        if len(metadata) != len(rows):
            raise ValueError('duplicate_identity')
        bindings = snapshot['reconciliation']['identity_bindings']
        if type(bindings) is not list:
            raise ValueError('invalid_bindings')
        entries = {}
        for item in bindings:
            if (type(item) is not dict or set(item) != {'repository_id', 'binding'}
                    or not positive_id(item['repository_id']) or item['repository_id'] not in metadata
                    or item['repository_id'] in entries or item['binding'] not in {'stable_id', 'name_or_alias'}):
                raise ValueError('invalid_binding')
            repo_id = item['repository_id']
            entries[repo_id] = {'repository': metadata[repo_id]['full_name']}
            if item['binding'] == 'stable_id':
                entries[repo_id]['repository_id'] = repo_id
        # Recompute cells from private repository metadata and match witnesses.
        # Consistent totals alone cannot establish the enrollment intersection.
        discovery = {**snapshot['discovery'], 'repositories': list(metadata.values())}
        reconciliation = {**snapshot['reconciliation'], 'entries': entries}
        if classify_registry_reconciliation(discovery, reconciliation) != scope:
            raise ValueError('scope_witness_mismatch')
    except (ValueError, KeyError, TypeError, AttributeError):
        raise EvidenceError('invalid_registry_scope') from None
    # The validator rejects every unallowlisted key; copy only the validated
    # count tree, so the public projection cannot mutate the private snapshot.
    return json.loads(canonical(scope))


def validate_schedule_claim(item: dict[str, Any], sha: str, now: datetime, expires: datetime) -> None:
    details = item['details']
    if (details.get('configuration_sha') != sha or not positive_id(details.get('workflow_id'))
            or details.get('workflow_file_mode') not in ('100644', '100755')
            or not isinstance(details.get('workflow_path'), str)
            or not WORKFLOW_PATH.fullmatch(details['workflow_path'])
            or not isinstance(details.get('workflow_blob_sha'), str)
            or not SHA.fullmatch(details['workflow_blob_sha'])):
        raise EvidenceError('unsupported_schedule_source_claim')
    if item['state'] == 'not_applicable':
        if (item['level'] != 'configured' or item['source_sha'] != sha or item['run_id'] is not None
                or details.get('schedule_expected') is not False or details.get('schedule_crons') != []):
            raise EvidenceError('unsupported_schedule_absence_claim')
        return
    if (details.get('schedule_expected') is not True or details.get('workflow_state') != 'active'
            or details.get('run_workflow_blob_sha') != details['workflow_blob_sha']):
        raise EvidenceError('unsupported_schedule_execution_claim')
    created = stamp(details['run_created_at'])
    if created > stamp(item['evidence_at']):
        raise EvidenceError('unsupported_schedule_freshness_claim')
    due = next_schedule_at(details['schedule_crons'], created)
    deadline = min(created + RUN_TTL, due + SCHEDULE_GRACE)
    if (stamp(details['next_schedule_at']) != due
            or details.get('schedule_grace_seconds') != int(SCHEDULE_GRACE.total_seconds())
            or stamp(details['fresh_until']) != deadline or now >= deadline or expires > deadline):
        raise EvidenceError('unsupported_schedule_freshness_claim')


def validate_run_claim(item: dict[str, Any], now: datetime, expires: datetime) -> None:
    if (not positive_id(item['run_id']) or not SHA.fullmatch(item['source_sha'])
            or item['level'] != 'executed' or item['details'].get('conclusion') != 'success'
            or item['details'].get('status') != 'completed'
            or now - stamp(item['evidence_at']) > RUN_TTL
            or stamp(item['evidence_at']) > now + timedelta(minutes=5)
            or expires > stamp(item['evidence_at']) + RUN_TTL):
        raise EvidenceError('unsupported_execution_claim')


def validate_snapshot(snapshot: dict[str, Any], now: datetime) -> None:
    try:
        if snapshot['schema_version'] != 1 or not SHA.fullmatch(snapshot['source_sha']):
            raise EvidenceError('invalid_snapshot_identity')
        generated, expires = stamp(snapshot['generated_at']), stamp(snapshot['expires_at'])
        if generated > now + timedelta(minutes=5) or now > expires or not timedelta(0) < expires - generated <= EVIDENCE_TTL:
            raise EvidenceError('stale_or_future_snapshot')
        public = snapshot['discovery']['source'] == 'public_owned'
        if (snapshot['discovery']['source'] == 'public_only' and snapshot['discovery']['complete']
                or snapshot['scope'] != (PUBLIC_SCOPE if public else DEFAULT_SCOPE)):
            raise EvidenceError('invalid_inventory_scope')
        identities = set()
        for row in snapshot['repositories']:
            if public and row['repository']['private'] is not False:
                raise EvidenceError('invalid_public_visibility')
            repo_id = row['repository']['id']
            if not positive_id(repo_id) or repo_id in identities:
                raise EvidenceError('duplicate_or_invalid_repository_id')
            identities.add(repo_id)
            if set(row['observations']) != set(CONTROLS):
                raise EvidenceError('missing_observations')
            for key, obs in row['observations'].items():
                if obs['state'] not in STATES or obs['level'] not in {'observed', 'configured', 'executed'}:
                    raise EvidenceError('invalid_observation_state')
                if not isinstance(obs['reason'], str) or len(obs['reason']) > 100:
                    raise EvidenceError('invalid_observation_reason')
                if not now - EVIDENCE_TTL <= stamp(obs['observed_at']) <= now + timedelta(minutes=5):
                    raise EvidenceError('future_observation')
                if key in {'current_ci', 'schedule_history'}:
                    nested = obs['details'].get('observations', [])
                    if not isinstance(nested, list):
                        raise EvidenceError('invalid_snapshot_structure')
                    for item in nested:
                        if item['state'] not in STATES or item['level'] not in {'observed', 'configured', 'executed'}:
                            raise EvidenceError('invalid_observation_state')
                        if not isinstance(item['reason'], str) or len(item['reason']) > 100:
                            raise EvidenceError('invalid_observation_reason')
                        if not now - EVIDENCE_TTL <= stamp(item['observed_at']) <= now + timedelta(minutes=5):
                            raise EvidenceError('future_observation')
                        # A failed/unknown sibling cannot hide an affirmative claim.
                        if item['state'] == 'pass':
                            validate_run_claim(item, now, expires)
                            if row['head_stable'] is not True or obs['source_sha'] != row['source_sha']:
                                raise EvidenceError('unsupported_commit_claim')
                            if key == 'current_ci' and item['source_sha'] != row['source_sha']:
                                raise EvidenceError('unsupported_commit_claim')
                        if key == 'schedule_history' and item['state'] in {'pass', 'not_applicable'}:
                            if row['head_stable'] is not True or obs['source_sha'] != row['source_sha']:
                                raise EvidenceError('unsupported_schedule_configuration_claim')
                            validate_schedule_claim(item, row['source_sha'], now, expires)
                    if nested and obs['state'] != combine(nested, now, obs['reason'], obs['source_sha'])['state']:
                        raise EvidenceError('inconsistent_composite_observation')
                if key == 'schedule_history' and obs['state'] in {'pass', 'not_applicable'} and obs['reason'] not in {
                        'inactive_repository', 'empty_repository'}:
                    nested = obs['details'].get('observations', [])
                    if (row['head_stable'] is not True or obs['source_sha'] != row['source_sha'] or not nested
                            or any(item['state'] not in {'pass', 'not_applicable'} for item in nested)
                            or (obs['state'] == 'not_applicable' and any(item['state'] != 'not_applicable' for item in nested))):
                        raise EvidenceError('unsupported_schedule_configuration_claim')
                if obs['state'] == 'pass' and key in {'current_ci', 'schedule_history'}:
                    nested = obs['details'].get('observations', [])
                    applicable = [item for item in nested if key != 'schedule_history' or item['state'] != 'not_applicable']
                    if obs['level'] != 'executed' or not applicable or any(item['state'] != 'pass' for item in applicable):
                        raise EvidenceError('unsupported_execution_claim')
                    if key == 'current_ci' and (row['head_stable'] is not True or
                            any(item['source_sha'] != row['source_sha'] for item in nested)):
                        raise EvidenceError('unsupported_commit_claim')
                if key == 'protection' and obs['state'] == 'pass':
                    proof = obs['details']
                    if obs['level'] != 'configured' or not (
                            proof.get('active_ruleset_ids') or proof.get('branch_protection_status') == 200):
                        raise EvidenceError('unsupported_configuration_claim')
                if key == 'enforcement' and obs['state'] == 'pass':
                    raise EvidenceError('enforcement_not_tested')
        for row in snapshot['repositories']:
            exceptions = row['observations']['exceptions']
            expiry = exceptions['details'].get('next_expiry')
            if expiry:
                deadline = stamp(expiry)
                if ((now >= deadline and exceptions['state'] == 'pass')
                        or (now < deadline and expires > deadline)):
                    raise EvidenceError('exception_expiry_exceeded')
        snapshot_registry_scope(snapshot)
    except (KeyError, TypeError, AttributeError):
        raise EvidenceError('invalid_snapshot_structure') from None


def finalize_snapshot(snapshot: dict[str, Any], collection_start: datetime,
                      collection_end: datetime) -> dict[str, Any]:
    """Age a newly collected snapshot only after its original claims validate."""
    try:
        start, end = stamp(collection_start.isoformat()), stamp(collection_end.isoformat())
        if start != stamp(snapshot['generated_at']) or end < start:
            raise EvidenceError('invalid_collection_clock')
    except (KeyError, TypeError, AttributeError):
        raise EvidenceError('invalid_collection_clock') from None
    # Validate before any copy/downgrade: elapsed time cannot launder a forged,
    # malformed, future-dated or already-expired affirmative claim into unknown.
    validate_snapshot(snapshot, start)
    result = copy.deepcopy(snapshot)
    for row in result['repositories']:
        for key in ('current_ci', 'schedule_history'):
            obs = row['observations'][key]
            nested = obs['details'].get('observations', [])
            changed = False
            for item in nested:
                if item['state'] != 'pass':
                    continue
                expired = (end >= stamp(item['details']['fresh_until']) if key == 'schedule_history'
                           else end - stamp(item['evidence_at']) > RUN_TTL)
                if expired:
                    item.update(state='stale', level='observed',
                                reason='schedule_evidence_expired' if key == 'schedule_history' else 'run_evidence_expired')
                    changed = True
            if changed:
                combined = combine(nested, stamp(obs['observed_at']), obs['reason'], obs['source_sha'])
                obs.update(state=combined['state'], level=combined['level'])
        exceptions = row['observations']['exceptions']
        expiry = exceptions['details'].get('next_expiry')
        if expiry and end >= stamp(expiry) and exceptions['state'] == 'pass':
            # Counts describe the original observation; individual review dates
            # are unavailable here, so do not invent new active/expired counts.
            exceptions.update(state='stale', level='observed', reason='exception_dates_expired_during_collection')
    result['expires_at'] = snapshot_deadline(result['repositories'], start, end).isoformat()
    validate_snapshot(result, end)
    return result


def drift_key(snapshot: dict[str, Any]) -> str:
    material = [{'id': row['repository']['id'], 'metadata': row['repository'],
                 'sha': row['source_sha'], 'states': {key: value['state'] for key, value in row['observations'].items()}}
                for row in snapshot['repositories']]
    drift = {'repositories': sorted(material, key=lambda row: row['id']),
             'reconciliation': snapshot['reconciliation']['counts']}
    scope = snapshot_registry_scope(snapshot)
    if scope is not None:
        drift['registry_scope'] = scope
    return digest(drift)


def public_report(snapshot: dict[str, Any]) -> dict[str, Any]:
    rows = snapshot['repositories']
    counts = {'observed_owned': len(rows), 'private': sum(row['repository']['private'] for row in rows),
              'archived': sum(row['repository']['archived'] for row in rows),
              'disabled': sum(row['repository']['disabled'] for row in rows),
              'forks': sum(row['repository']['fork'] for row in rows),
              'empty_observed': sum(row['empty'] is True for row in rows),
              'active_including_forks': sum(not row['repository']['archived'] and not row['repository']['disabled'] for row in rows),
              'legacy_eligible': sum(not any(row['repository'][key] for key in ('archived', 'disabled', 'fork')) for row in rows)}
    count_names = ('matched', 'renamed', 'unregistered', 'known_unavailable',
                   'duplicate_registry_entries', 'new_since_privacy_baseline')
    reconciliation = {name: snapshot['reconciliation']['counts'][name] for name in count_names}
    report = {'schema_version': 1, 'visibility': 'aggregate_only', 'assurance': 'not_certified',
            'generated_at': snapshot['generated_at'], 'expires_at': snapshot['expires_at'],
            'source_repository': SOURCE_REPOSITORY, 'source_sha': snapshot['source_sha'],
            'source_run_id': snapshot['source_run_id'], 'python_version': snapshot['python_version'],
            'scope': snapshot['scope'], 'discovery_source': snapshot['discovery']['source'],
            'inventory_complete_for_declared_scope': snapshot['discovery']['complete'],
            'unobservable_owned_total': None, 'counts': counts, 'reconciliation': reconciliation,
            'controls': {key: {state: sum(row['observations'][key]['state'] == state for row in rows)
                               for state in STATES} for key in CONTROLS},
            'baselines': [{key: item[key] for key in
                           ('scope', 'observed_at', 'count', 'expected_historical_count',
                            'source_sha256', 'compliance_trend_comparable')}
                          for item in snapshot['baselines']], 'evidence_sha256': digest(snapshot),
            'drift_key': drift_key(snapshot), 'input_hashes': snapshot.get('input_hashes', {})}
    scope = snapshot_registry_scope(snapshot)
    if scope is not None:
        report['registry_scope'] = scope
    return report



def validate_public(report: dict[str, Any], now: datetime, require_complete: bool = False) -> None:
    """Reject stale/tampered reports before issue updates or external consumption."""
    try:
        if (report['assurance'] != 'not_certified' or report['visibility'] != 'aggregate_only'
                or report['source_repository'] != SOURCE_REPOSITORY
                or not SHA.fullmatch(report['source_sha'])):
            raise EvidenceError('invalid_public_identity')
        generated, expires = stamp(report['generated_at']), stamp(report['expires_at'])
        if generated > now + timedelta(minutes=5) or now > expires or not timedelta(0) < expires - generated <= EVIDENCE_TTL:
            raise EvidenceError('stale_public_evidence')
        if require_complete and report['inventory_complete_for_declared_scope'] is not True:
            raise EvidenceError('partial_inventory_not_authoritative')
        public = report['discovery_source'] == 'public_owned'
        if report['scope'] != (PUBLIC_SCOPE if public else DEFAULT_SCOPE) or (
                public and report['counts']['private'] != 0):
            raise EvidenceError('invalid_inventory_scope')
        if report['discovery_source'] == 'public_only' and report['inventory_complete_for_declared_scope']:
            raise EvidenceError('partial_inventory_not_authoritative')
        count = report['counts']['observed_owned']
        if type(count) is not int or count < 0 or set(report['controls']) != set(CONTROLS):
            raise EvidenceError('invalid_denominator')
        for values in report['controls'].values():
            if set(values) != set(STATES) or any(type(n) is not int or n < 0 for n in values.values()) or sum(values.values()) != count:
                raise EvidenceError('aggregate_count_mismatch')
        if report['controls']['enforcement']['pass']:
            raise EvidenceError('enforcement_not_tested')
        if 'registry_scope' in report:
            try:
                validate_scope_classification(
                    report['registry_scope'], observed_total=count,
                    eligible_total=report['counts']['legacy_eligible'],
                    matched_total=report['reconciliation']['matched'],
                    unregistered_total=report['reconciliation']['unregistered'],
                    private_total=report['counts']['private'],
                    discovery_complete=report['inventory_complete_for_declared_scope'],
                    known_unavailable=report['reconciliation']['known_unavailable'],
                    duplicate_registry_entries=report['reconciliation']['duplicate_registry_entries'])
            except ValueError:
                raise EvidenceError('invalid_registry_scope') from None
    except (KeyError, TypeError, AttributeError):
        raise EvidenceError('invalid_public_structure') from None


def markdown(report: dict[str, Any]) -> str:
    scope = 'owned public repositories' if report['discovery_source'] == 'public_owned' else 'credential-visible scope'
    lines = [START, '## F01 estate evidence', '',
             f"Observed owned repositories: **{report['counts']['observed_owned']}**.",
             f"Inventory complete for {scope}: **{report['inventory_complete_for_declared_scope']}**.",
             'Unobservable owned total is unknown. This is not an estate compliance certificate.', '',
             '| Control | Pass | Fail | Unknown | Stale | Not applicable |', '| --- | ---: | ---: | ---: | ---: | ---: |']
    for key in CONTROLS:
        lines.append('| ' + key + ' | ' + ' | '.join(str(report['controls'][key][state]) for state in STATES) + ' |')
    if 'registry_scope' in report:
        scope = report['registry_scope']
        lines += ['', '### Registry eligibility and matching', '',
                  'The historical active non-fork count includes the producer, account defaults and PR-disabled repositories.',
                  'PR automation separately requires public visibility and enabled PRs. Managed adoption also requires governance review.',
                  'These counts do not accept a policy, change control results or enroll a repository.', '',
                  '| Scope | Registered public | Registered private | Unmatched public | Unmatched private |',
                  '| --- | ---: | ---: | ---: | ---: |']
        for key, label in (('active_nonfork', 'Active non-fork (historical inventory scope)'), ('active_fork', 'Active fork'),
                           ('archived', 'Archived'), ('disabled', 'Disabled')):
            bucket = scope['by_scope'][key]
            values = [bucket[registration][visibility] for registration in ('registered', 'unregistered')
                      for visibility in ('public', 'private')]
            lines.append('| ' + label + ' | ' + ' | '.join(map(str, values)) + ' |')
        lines += ['', 'Overlapping flags are counted once: disabled, then archived, then active fork, then active non-fork.',
                  f"Matched identities: {scope['identity_binding']['stable_id']} bound to a registry ID; "
                  f"{scope['identity_binding']['name_or_alias']} currently resolved by name or alias."]
    lines += ['', 'Protection passes mean observed configuration only. CI passes cover observed exact-commit checks, not proven merge enforcement.',
              'Schedule history uses exact-source cron configuration and bounded execution freshness; missing source or scheduled runs remain unknown.',
              f"Generated: {report['generated_at']}; expires: {report['expires_at']}.",
              f"Source: `{report['source_sha']}`; audit run: `{report['source_run_id']}`.", END]
    return '\n'.join(lines)


def exclusive_write(path: Path, content: bytes, mode: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, 'O_NOFOLLOW', 0), mode)
        with os.fdopen(fd, 'wb') as handle:
            handle.write(content)
    except OSError:
        raise EvidenceError('output_not_fresh_or_writable') from None


def write_outputs(snapshot: dict[str, Any], private_path: Path, public_dir: Path, now: datetime) -> dict[str, Any]:
    validate_snapshot(snapshot, now)
    if private_path.resolve().is_relative_to(public_dir.resolve()):
        raise EvidenceError('private_output_inside_public_directory')
    report = public_report(snapshot)
    exclusive_write(private_path, canonical(snapshot) + b'\n', 0o600)
    files = {'estate-evidence.json': json.dumps(report, indent=2, sort_keys=True).encode() + b'\n',
             'estate-evidence.md': markdown(report).encode() + b'\n'}
    checksums = ''.join(hashlib.sha256(data).hexdigest() + '  ' + name + '\n' for name, data in files.items())
    for name, data in files.items():
        exclusive_write(public_dir / name, data, 0o644)
    exclusive_write(public_dir / 'CHECKSUMS.sha256', checksums.encode(), 0o644)
    return report


def reconcile_text(body: str, block: str) -> str:
    legacy_start, legacy_end = '<!-- estate-conformance:start -->', '<!-- estate-conformance:end -->'
    for left, right in ((START, END), (legacy_start, legacy_end)):
        if body.count(left) != body.count(right) or body.count(left) > 1:
            raise EvidenceError('ambiguous_issue_markers')
        if left in body and body.index(left) > body.index(right):
            raise EvidenceError('ambiguous_issue_markers')
    # Retire the bounded legacy-generated section, never preserve private rows in
    # a newly published aggregate receipt. Notes outside generated blocks survive.
    if legacy_start in body:
        before, rest = body.split(legacy_start, 1)
        _, after = rest.split(legacy_end, 1)
        body = before + ('' if START in body else block) + after
    if START in body:
        left, rest = body.split(START, 1)
        _, right = rest.split(END, 1)
        return left + block + right
    return body.rstrip() + '\n\n' + block


def schema_check(document: dict[str, Any], path: Path) -> None:
    # Only a repository-owned local schema is compiled; no remote references.
    import fastjsonschema
    from _schema_validation import SchemaError, SchemaReferenceError, compile_schema
    schema = json.loads(path.read_text(encoding='utf-8'))
    try:
        compile_schema(schema)(document)
    except SchemaReferenceError:
        raise EvidenceError('remote_schema_reference') from None
    except (fastjsonschema.JsonSchemaException, SchemaError):
        raise EvidenceError('schema_validation_failed') from None


def baselines(root: Path) -> list[dict[str, Any]]:
    inputs = [('audits/latest/estate-conformance.json', 'legacy_active_nonfork', 163),
              ('conductor/tracks/privacy_secrets_rollout_20261110/metadata.json', 'privacy_all_owned', 303)]
    result = []
    for relative, scope, expected in inputs:
        path = root / relative
        data = path.read_bytes()
        content = json.loads(data)
        if scope == 'legacy_active_nonfork':
            count = content.get('repository_count', len(content.get('repositories', [])))
            observed_at = content.get('generated_at')
        else:
            count = content['inventory_counts']['total']
            observed_at = content['rollout_checkpoint']['as_of']
        # Historical inputs are preserved, never silently rewritten to current counts.
        result.append({'scope': scope, 'observed_at': observed_at, 'count': count,
                       'expected_historical_count': expected, 'source_sha256': hashlib.sha256(data).hexdigest(),
                       'compliance_trend_comparable': False})
    return result


def selected_public_ids(api: Any, inventory: dict[str, Any], expected: str) -> set[int]:
    """Skip control probes outside the explicitly selected, public installation scope."""
    selected = pages(api, '/installation/repositories', 'repositories')
    live = {r['id']: r['full_name'] for r in inventory['repositories']}
    if (not selected.complete or not selected.items or any(
            r.get('private') is not False or r.get('visibility') != 'public'
            or r['id'] not in live or live[r['id']] != r.get('full_name') for r in selected.items)):
        raise EvidenceError('installation_public_scope_changed')
    identifiers = {r['id'] for r in selected.items}
    if digest(sorted(identifiers)) != expected:
        raise EvidenceError('installation_public_scope_changed')
    return identifiers


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--owner', default='edithatogo')
    parser.add_argument('--public-owner-only', action='store_true')
    parser.add_argument('--selected-installation', action='store_true')
    parser.add_argument('--registry', type=Path, default=Path('registry/repositories.json'))
    parser.add_argument('--private-output', type=Path, required=True)
    parser.add_argument('--public-dir', type=Path, required=True)
    parser.add_argument('--source-sha', default=os.environ.get('GITHUB_SHA', ''))
    parser.add_argument('--run-id', type=int, default=int(os.environ.get('GITHUB_RUN_ID', '0')))
    parser.add_argument('--workers', type=int, default=4)
    args = parser.parse_args(argv)
    selection_digest = os.environ.pop('ESTATE_PUBLIC_SELECTION_SHA256', '')
    if args.selected_installation and (not args.public_owner_only or not re.fullmatch(r'[0-9a-f]{64}', selection_digest)):
        print('{"error":"invalid_installation_scope"}')
        return 2
    if not re.fullmatch(r'[A-Za-z0-9-]+', args.owner) or not SHA.fullmatch(args.source_sha) or not 1 <= args.workers <= 4:
        print('{"error":"invalid_audit_arguments"}')
        return 2
    # Retrieve each candidate before selecting it; no short-circuit leaves a token behind.
    tokens = [os.environ.pop(key, '') for key in ('ESTATE_AUDIT_TOKEN', 'GH_TOKEN', 'GITHUB_TOKEN')]
    token = next((item for item in tokens if item), '')
    root = Path(__file__).resolve().parents[1]
    try:
        if not token:
            raise EvidenceError('estate_credential_unavailable')
        api = API(token, follow_renames=not args.public_owner_only)
        now = datetime.now(UTC)
        registry = json.loads(args.registry.read_text(encoding='utf-8-sig'))['repositories']
        inventory = discover(api, args.owner, public_owner_only=args.public_owner_only)
        if args.public_owner_only and not inventory['complete']:
            raise EvidenceError('incomplete_public_inventory')
        selected = selected_public_ids(api, inventory, selection_digest) if args.selected_installation else None
        reconciliation = reconcile(api, registry, inventory['repositories'], args.owner, now,
                                   public_owner_only=args.public_owner_only)
        reconciliation['scope_classification'] = classify_registry_reconciliation(inventory, reconciliation)
        entries = reconciliation['entries']
        def collect(repo):
            if selected is not None and repo['id'] not in selected:
                return empty_row(repo, now)
            try:
                return collect_repo(api, repo, entries.get(repo['id'], {}), now)
            except (OSError, ValueError, KeyError, TypeError, AttributeError):
                return empty_row(repo, now)
        with ThreadPoolExecutor(max_workers=args.workers) as executor:
            rows = list(executor.map(collect, inventory['repositories']))
        snapshot = make_snapshot(rows, inventory, reconciliation, now, args.source_sha, args.run_id, baselines(root))
        snapshot['input_hashes'] = {name: hashlib.sha256(path.read_bytes()).hexdigest() for name, path in {
            'registry': args.registry, 'collector': Path(__file__),
            'registry_classifier': root / 'scripts/estate_registry_reconciliation.py',
            'private_schema': root / 'schemas/estate-evidence.schema.json',
            'public_schema': root / 'schemas/estate-evidence-public.schema.json'}.items()}
        schema_check(snapshot, root / 'schemas/estate-evidence.schema.json')
        snapshot = finalize_snapshot(snapshot, now, datetime.now(UTC))
        schema_check(snapshot, root / 'schemas/estate-evidence.schema.json')
        schema_check(public_report(snapshot), root / 'schemas/estate-evidence-public.schema.json')
        report = write_outputs(snapshot, args.private_output, args.public_dir, datetime.now(UTC))
        print(json.dumps(report, sort_keys=True))  # Strictly allowlisted aggregates, never raw rows.
        return 0 if inventory['complete'] else 3
    except EvidenceError as error:
        code = str(error) if re.fullmatch(r'[a-z_]{1,64}', str(error)) else 'invalid_evidence'
        print(json.dumps({'error': code}))
        return 2
    except (OSError, ValueError, KeyError, TypeError, ImportError):
        print('{"error":"evidence_collection_or_validation_unavailable"}')
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
