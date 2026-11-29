"""Bounded synthetic outcome follow-up, not evidence authentication or promotion."""

import re
from collections import defaultdict
from datetime import datetime, timedelta

MAX_ATTEMPTS = 10_000
MAX_EVENTS = 50_000
ATTEMPT_FIELDS = {'decision_sha256', 'decided_at', 'decision_actor'}
EVENT_FIELDS = {'event_id', 'attempt_id', 'decision_sha256', 'observer',
                'evidence_sha256', 'observed_through', 'received_at', 'label'}
STATES = ('pending', 'overdue_missing', 'mature_unknown',
          'mature_no_adverse_observed', 'adverse_observed')
LABELS = ('no_adverse_observed', 'adverse', 'unknown')


class FollowupError(ValueError):
    """Fixed reason code, never private input content."""


def _matches(value, pattern):
    return isinstance(value, str) and re.fullmatch(pattern, value) is not None


def _identifier(value):
    return _matches(value, r'[a-z0-9_.-]{1,100}')


def _digest(value):
    return _matches(value, r'[0-9a-f]{64}')


def _time(value):
    if not _matches(value, r'[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z'):
        raise FollowupError('invalid_utc_timestamp')
    try:
        return datetime.fromisoformat(value.replace('Z', '+00:00'))
    except ValueError:
        raise FollowupError('invalid_utc_timestamp') from None


def _rate(n, d):
    return {'numerator': n, 'denominator': d, 'rate': n / d if d else None}


def summarize(attempts, events, *, as_of, followup_days, scope='synthetic'):
    """Summarize a caller-frozen cohort of accepted synthetic decisions.

    The supplied decoded objects, actor identities and receipt digests are not
    authenticated by this function. A distinct observer ID is necessary but
    not sufficient to establish actual independence. No outcome is inferred
    from absence of evidence, and later receipts cannot populate prior reports.
    """
    if (scope != 'synthetic' or type(followup_days) is not int or not 1 <= followup_days <= 90
            or not isinstance(attempts, dict) or not 0 < len(attempts) <= MAX_ATTEMPTS
            or not isinstance(events, list) or len(events) > MAX_EVENTS):
        raise FollowupError('invalid_scope_or_limits')
    cutoff = _time(as_of)
    starts, deadlines = {}, {}
    decision_receipts = set()
    for key, attempt in attempts.items():
        if (not _identifier(key) or not isinstance(attempt, dict) or set(attempt) != ATTEMPT_FIELDS
                or not _digest(attempt['decision_sha256']) or not _identifier(attempt['decision_actor'])):
            raise FollowupError('invalid_attempt')
        if attempt['decision_sha256'] in decision_receipts:
            raise FollowupError('duplicate_decision_receipt')
        decision_receipts.add(attempt['decision_sha256'])
        start = _time(attempt['decided_at'])
        if start > cutoff:
            raise FollowupError('future_attempt')
        starts[key] = start
        try:
            deadlines[key] = start + timedelta(days=followup_days)
        except OverflowError:
            raise FollowupError('invalid_deadline') from None

    seen, available = {}, defaultdict(list)
    evidence_receipts = set()
    for event in events:
        if (not isinstance(event, dict) or set(event) != EVENT_FIELDS
                or not all(_identifier(event[k]) for k in ('event_id', 'attempt_id', 'observer'))
                or not _digest(event['decision_sha256']) or not _digest(event['evidence_sha256'])
                or event['label'] not in LABELS):
            raise FollowupError('invalid_event')
        key, identity = event['attempt_id'], event['event_id']
        if (key not in attempts or event['decision_sha256'] != attempts[key]['decision_sha256']
                or event['observer'] == attempts[key]['decision_actor']):
            raise FollowupError('unbound_or_self_assessed_event')
        through, received = _time(event['observed_through']), _time(event['received_at'])
        if not starts[key] <= through <= received:
            raise FollowupError('invalid_event_chronology')
        if identity in seen:
            if seen[identity] != event:
                raise FollowupError('conflicting_event_replay')
            continue
        if event['evidence_sha256'] in evidence_receipts:
            raise FollowupError('duplicate_evidence_receipt')
        evidence_receipts.add(event['evidence_sha256'])
        seen[identity] = event
        if received <= cutoff:
            available[key].append((through, event['label']))

    counts = dict.fromkeys(STATES, 0)
    for key, due in deadlines.items():
        observations = available[key]
        if any(label == 'adverse' for _, label in observations):
            state = 'adverse_observed'
        elif cutoff < due:
            state = 'pending'
        else:
            mature = [(through, label) for through, label in observations if through >= due]
            if not mature:
                state = 'overdue_missing'
            else:
                latest = max(through for through, _ in mature)
                labels = {label for through, label in mature if through == latest}
                state = ('mature_no_adverse_observed' if labels == {'no_adverse_observed'}
                         else 'mature_unknown')
        counts[state] += 1
    adverse = counts['adverse_observed']
    known = adverse + counts['mature_no_adverse_observed']
    return {'schema_version': 1, 'scope': scope, 'as_of': as_of, 'followup_days': followup_days,
            'counts': counts, 'known_outcome_coverage': _rate(known, len(attempts)),
            'adverse_fraction_among_known': _rate(adverse, known),
            'input_provenance_verified': False, 'independence_verified': False,
            'promotion_authorized': False, 'write_authorized': False}
