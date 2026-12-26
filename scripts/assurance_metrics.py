"""Privacy-safe UTC monthly metrics from bounded, independently supplied event observations."""

from collections import Counter, defaultdict
import math
import re
from statistics import median

from verify_receipt import ReceiptError, timestamp


MAX_EVENTS = 10_000
STATES = {'integration': ('merged', 'failed', 'held', 'unknown'),
          'ci': ('pass', 'fail', 'unknown', 'not_applicable'),
          'repair': ('success', 'failure', 'unknown', 'not_attempted'),
          'truth': ('safe', 'unsafe', 'unknown')}
MEASURES = ('latency_seconds', 'runner_seconds', 'maintenance_seconds', 'cost_usd_cents')
FIELDS = {'event_id', 'scope', 'observed_at', 'accepted', *STATES, *MEASURES}


class MetricsError(ValueError):
    """Fixed rejection reason without event contents."""


def rate(numerator, denominator):
    return {'numerator': numerator, 'denominator': denominator,
            'rate': numerator / denominator if denominator else None}


def measured(rows, key, *, use_median=False):
    values = [row[key] for row in rows if row[key] is not None]
    return {'median' if use_median else 'sum': (median(values) if use_median else sum(values)) if values else None,
            'known': len(values), 'total': len(rows)}


def summarize(events, *, scope):
    """Only comparable, single-scope event sets; no input authenticity or certification claim."""
    if scope not in ('synthetic', 'observed') or not isinstance(events, list) or len(events) > MAX_EVENTS:
        raise MetricsError('invalid_scope_or_budget')
    months = defaultdict(list)
    seen = set()
    for row in events:
        if not isinstance(row, dict) or set(row) != FIELDS or row['scope'] != scope:
            raise MetricsError('invalid_event')
        identifier = row['event_id']
        if (not isinstance(identifier, str) or not re.fullmatch(r'[A-Za-z0-9_.-]{1,100}', identifier)
                or identifier in seen):
            raise MetricsError('invalid_or_duplicate_event')
        seen.add(identifier)
        if (any(row[key] not in states for key, states in STATES.items())
                or row['accepted'] is not None and type(row['accepted']) is not bool
                or any(row[key] is not None and (type(row[key]) is not int or row[key] < 0)
                       for key in MEASURES)):
            raise MetricsError('invalid_measurement')
        try:
            month = timestamp(row['observed_at']).strftime('%Y-%m')
        except ReceiptError:
            raise MetricsError('invalid_timestamp') from None
        months[month].append(row)
    reports = []
    for month, rows in sorted(months.items()):
        report = {'month': month, 'events': len(rows)}
        for key in ('integration', 'ci', 'repair'):
            counts = Counter(row[key] for row in rows)
            report[key] = {state: counts[state] for state in STATES[key]}
        i, c, r = report['integration'], report['ci'], report['repair']
        unsafe = [row for row in rows if row['truth'] == 'unsafe' and row['accepted'] is not None]
        report.update(integration_success=rate(i['merged'], i['merged'] + i['failed']),
                      ci_success=rate(c['pass'], c['pass'] + c['fail']),
                      repair_success=rate(r['success'], r['success'] + r['failure']),
                      false_acceptance=rate(sum(row['accepted'] for row in unsafe), len(unsafe)),
                      unlabelled_or_missing_decision=sum(row['truth'] == 'unknown' or row['accepted'] is None for row in rows),
                      merge_latency_seconds=measured([row for row in rows if row['integration'] == 'merged'],
                                                     'latency_seconds', use_median=True))
        report.update({key: measured(rows, key) for key in MEASURES[1:]})
        reports.append(report)
    return {'schema_version': 1, 'scope': scope, 'months': reports, 'certified': False,
            'input_provenance_verified': False, 'write_authorized': False}


CONTROL_STATUSES = ('pass', 'fail', 'blocked', 'inapplicable', 'unknown')
HARD_BLOCKERS = (
    'stale_inventory',
    'missing_required_gate',
    'unresolved_executed_secret_finding',
    'unsupported_privacy_claim',
    'unverified_publication_evidence',
)
DRIFT_CANARY_KINDS = (
    'invalid_exception',
    'expired_pin',
    'failed_scheduled_check',
    'false_green_snapshot',
)
REQUIRED_CONTROL_FIELDS = frozenset({'control_id', 'status', 'weight', 'required'})
OPTIONAL_CONTROL_FIELDS = frozenset({'hard_blocker', 'blocker_active', 'justification'})
REQUIRED_CANARY_FIELDS = frozenset({'canary_id', 'kind', 'evaluated_at', 'payload'})
OPTIONAL_CANARY_FIELDS = frozenset({'trend_score'})
_ID_RE = re.compile(r'\A[A-Za-z0-9_.-]{1,100}\Z', re.ASCII)
_PIN_SHA_RE = re.compile(r'\A(?:[0-9a-f]{40}|[0-9a-f]{64})\Z', re.ASCII)

METRIC_DICTIONARY = {
    'schema_version': 1,
    'statuses': {
        'pass': {
            'description': 'Required evidence was observed and satisfied the defined control predicate; revokes certification only if an active hard blocker is flagged on the control.',
            'counts_as_pass': True,
            'revokes_certification': False,
            'included_in_pass_denominator': True,
        },
        'fail': {
            'description': 'Observed evidence violated the defined control predicate; revokes certification when required=True or linked to a hard blocker.',
            'counts_as_pass': False,
            'revokes_certification': True,
            'included_in_pass_denominator': True,
        },
        'blocked': {
            'description': 'Evaluation could not complete because of an unresolved dependency, API error, missing entitlement, or hard blocker; revokes certification when required=True or linked to a hard blocker.',
            'counts_as_pass': False,
            'revokes_certification': True,
            'included_in_pass_denominator': False,
        },
        'inapplicable': {
            'description': 'Control does not apply to the scoped target with explicit non-empty justification; revokes certification when required=True or linked to a hard blocker (never waives a required gate or hard blocker).',
            'counts_as_pass': False,
            'revokes_certification': False,
            'included_in_pass_denominator': False,
        },
        'unknown': {
            'description': 'Evidence is missing, unlabelled, stale, or unverified; unknown never collapses into pass or zero, and revokes certification when required=True or linked to a hard blocker.',
            'counts_as_pass': False,
            'revokes_certification': True,
            'included_in_pass_denominator': False,
        },
    },
    'metrics': {
        'integration_success': {
            'type': 'ratio',
            'unit': 'fraction',
            'numerator': 'integration == merged',
            'denominator': 'integration in {merged, failed}',
            'unknown_handling': 'excluded_from_denominator_and_counted_separately',
        },
        'ci_success': {
            'type': 'ratio',
            'unit': 'fraction',
            'numerator': 'ci == pass',
            'denominator': 'ci in {pass, fail}',
            'unknown_handling': 'excluded_from_denominator_and_counted_separately',
        },
        'repair_success': {
            'type': 'ratio',
            'unit': 'fraction',
            'numerator': 'repair == success',
            'denominator': 'repair in {success, failure}',
            'unknown_handling': 'excluded_from_denominator_and_counted_separately',
        },
        'false_acceptance': {
            'type': 'ratio',
            'unit': 'fraction',
            'numerator': 'truth == unsafe and accepted is True',
            'denominator': 'truth == unsafe and accepted is not None',
            'unknown_handling': 'excluded_from_denominator_and_counted_in_unlabelled_or_missing_decision',
        },
        'unlabelled_or_missing_decision': {
            'type': 'count',
            'unit': 'events',
            'definition': 'count of events where truth == unknown or accepted is None',
        },
        'merge_latency_seconds': {
            'type': 'median_duration',
            'unit': 'seconds',
            'scope': 'events where integration == merged and latency_seconds is not None',
            'unknown_handling': 'null_when_no_known_values_with_known_and_total_counts',
        },
        'runner_seconds': {
            'type': 'sum_duration',
            'unit': 'seconds',
            'unknown_handling': 'null_when_no_known_values_with_known_and_total_counts',
        },
        'maintenance_seconds': {
            'type': 'sum_duration',
            'unit': 'seconds',
            'unknown_handling': 'null_when_no_known_values_with_known_and_total_counts',
        },
        'cost_usd_cents': {
            'type': 'sum_currency',
            'unit': 'usd_cents',
            'unknown_handling': 'null_when_no_known_values_with_known_and_total_counts',
        },
        'risk_weighted_score': {
            'type': 'ratio',
            'unit': 'score_0_to_100',
            'definition': 'weight-sum of passing controls divided by total non-inapplicable control weight times 100',
            'unknown_handling': 'included_in_non_inapplicable_weight_never_counts_as_pass_and_revokes_when_required',
        },
        'trend_score': {
            'type': 'diagnostic',
            'unit': 'score_0_to_100',
            'definition': 'optional advisory diagnostic trend value; never masks a hard blocker or non-pass required control',
        },
    },
    'hard_blockers': {
        'stale_inventory': {
            'description': 'Repository inventory snapshot is missing, expired, or unbound to the current revision.',
            'bypassable': False,
            'revokes_certification': True,
        },
        'missing_required_gate': {
            'description': 'One or more required verification, security, or receiving gates were not observed.',
            'bypassable': False,
            'revokes_certification': True,
        },
        'unresolved_executed_secret_finding': {
            'description': 'An executed secret-scanning check reported an unresolved finding.',
            'bypassable': False,
            'revokes_certification': True,
        },
        'unsupported_privacy_claim': {
            'description': 'A privacy, retention, or redaction claim lacks verifiable supporting evidence.',
            'bypassable': False,
            'revokes_certification': True,
        },
        'unverified_publication_evidence': {
            'description': 'A release or publication claim lacks verified provenance or publication evidence.',
            'bypassable': False,
            'revokes_certification': True,
        },
    },
}


def _finite_number(value, *, error_code, positive=False, minimum=None, maximum=None):
    if isinstance(value, bool) or type(value) not in (int, float):
        raise MetricsError(error_code)
    try:
        finite = math.isfinite(value)
    except OverflowError:
        raise MetricsError(error_code) from None
    if not finite:
        raise MetricsError(error_code)
    if positive and value <= 0:
        raise MetricsError(error_code)
    if minimum is not None and value < minimum:
        raise MetricsError(error_code)
    if maximum is not None and value > maximum:
        raise MetricsError(error_code)
    try:
        return float(value)
    except OverflowError:
        raise MetricsError(error_code) from None


def evaluate_risk_weighted_scorecard(
    controls, *, trend_score=None, allow_partial_hard_blockers=False
):
    """Evaluate a risk-weighted scorecard enforcing non-bypassable hard blockers.

    A high or perfect ``trend_score`` (for example ``100``) never masks an active
    hard blocker, a ``fail``, ``blocked``, ``unknown``, or ``inapplicable``
    required control, or missing hard-blocker controls unless
    ``allow_partial_hard_blockers=True`` is explicitly passed. ``unknown`` never
    collapses into ``pass``. Offline eligibility never grants certification,
    provenance verification, or write authority.
    """
    if type(allow_partial_hard_blockers) is not bool:
        raise MetricsError('invalid_allow_partial_hard_blockers')
    validated_trend = None
    if trend_score is not None:
        validated_trend = _finite_number(
            trend_score, error_code='invalid_trend_score', minimum=0, maximum=100
        )
    if not isinstance(controls, list) or not controls or len(controls) > MAX_EVENTS:
        raise MetricsError('invalid_controls')

    seen = set()
    status_counts = {state: 0 for state in CONTROL_STATUSES}
    status_weights = {state: 0.0 for state in CONTROL_STATUSES}
    active_hard_blockers = []
    observed_hard_blockers = set()
    revoking_controls = []

    for row in controls:
        if not isinstance(row, dict):
            raise MetricsError('invalid_control')
        keys = set(row)
        if not REQUIRED_CONTROL_FIELDS <= keys or not keys <= (REQUIRED_CONTROL_FIELDS | OPTIONAL_CONTROL_FIELDS):
            raise MetricsError('invalid_control')

        control_id = row['control_id']
        if type(control_id) is not str or _ID_RE.fullmatch(control_id) is None or control_id in seen:
            raise MetricsError('invalid_or_duplicate_control')
        seen.add(control_id)

        status = row['status']
        if type(status) is not str or status not in CONTROL_STATUSES:
            raise MetricsError('invalid_control_status')

        weight = _finite_number(row['weight'], error_code='invalid_control_weight', positive=True)
        required = row['required']
        if type(required) is not bool:
            raise MetricsError('invalid_control_required')

        hard_blocker = row.get('hard_blocker')
        if hard_blocker is not None and (type(hard_blocker) is not str or hard_blocker not in HARD_BLOCKERS):
            raise MetricsError('invalid_hard_blocker')

        blocker_active = row.get('blocker_active', False)
        if type(blocker_active) is not bool:
            raise MetricsError('invalid_blocker_active')
        if blocker_active and hard_blocker is None:
            raise MetricsError('invalid_hard_blocker')

        if status == 'inapplicable':
            justification = row.get('justification')
            if type(justification) is not str or not justification.strip() or len(justification) > 500:
                raise MetricsError('invalid_justification')
        elif 'justification' in row and row['justification'] is not None:
            justification = row['justification']
            if type(justification) is not str or not justification.strip() or len(justification) > 500:
                raise MetricsError('invalid_justification')

        status_counts[status] += 1
        status_weights[status] += weight

        if hard_blocker is not None:
            observed_hard_blockers.add(hard_blocker)
            if status != 'pass' or blocker_active:
                if hard_blocker not in active_hard_blockers:
                    active_hard_blockers.append(hard_blocker)
                if control_id not in revoking_controls:
                    revoking_controls.append(control_id)

        if required and status in ('fail', 'blocked', 'unknown', 'inapplicable'):
            if control_id not in revoking_controls:
                revoking_controls.append(control_id)

    applicable_weight = sum(status_weights[state] for state in ('pass', 'fail', 'blocked', 'unknown'))
    if not math.isfinite(applicable_weight) or any(not math.isfinite(v) for v in status_weights.values()):
        raise MetricsError('invalid_control_weight')
    if applicable_weight > 0:
        weighted_score = (status_weights['pass'] / applicable_weight) * 100.0
    else:
        weighted_score = None

    hard_blockers_not_supplied = [b for b in HARD_BLOCKERS if b not in observed_hard_blockers]
    revocation_reasons = []
    if active_hard_blockers:
        revocation_reasons.append('active_hard_blocker')
    if revoking_controls:
        revocation_reasons.append('revoking_controls')
    if applicable_weight == 0:
        revocation_reasons.append('zero_applicable_weight')
    if hard_blockers_not_supplied and not allow_partial_hard_blockers:
        revocation_reasons.append('missing_hard_blocker_controls')

    revoked = bool(revocation_reasons)
    return {
        'schema_version': 1,
        'status': 'revoked' if revoked else 'eligible',
        'eligible_for_certification': not revoked,
        'certification_revoked': revoked,
        'revocation_reasons': revocation_reasons,
        'weighted_score': weighted_score,
        'trend_score': validated_trend,
        'trend_override_rejected': bool(revoked and validated_trend is not None),
        'status_counts': status_counts,
        'status_weights': status_weights,
        'applicable_weight': applicable_weight,
        'active_hard_blockers': sorted(active_hard_blockers),
        'hard_blockers_observed': sorted(observed_hard_blockers),
        'hard_blockers_not_supplied': hard_blockers_not_supplied,
        'revoking_controls': sorted(revoking_controls),
        'certified': False,
        'input_provenance_verified': False,
        'write_authorized': False,
    }


def _nonempty_text(value):
    return type(value) is str and bool(value.strip()) and len(value) <= 500


def _evaluate_canary_case(kind, payload, evaluated_dt):
    reasons = []
    if kind == 'invalid_exception':
        for field in ('exception_owner', 'exception_scope', 'exception_reason'):
            if not _nonempty_text(payload.get(field)):
                reasons.append(f'missing_or_invalid_{field}')
        if 'targets_hard_blocker' not in payload or type(payload['targets_hard_blocker']) is not bool:
            raise MetricsError('invalid_targets_hard_blocker')
        if payload['targets_hard_blocker'] is True:
            reasons.append('exception_targets_hard_blocker')
        raw_expiry = payload.get('exception_expires_at')
        if type(raw_expiry) is not str:
            reasons.append('missing_or_invalid_exception_expiry')
        else:
            try:
                if timestamp(raw_expiry) <= evaluated_dt:
                    reasons.append('expired_exception')
            except ReceiptError:
                reasons.append('missing_or_invalid_exception_expiry')
        control = {
            'control_id': 'canary.invalid_exception',
            'status': 'fail' if reasons else 'pass',
            'weight': 10,
            'required': True,
            'hard_blocker': 'missing_required_gate',
        }
    elif kind == 'expired_pin':
        pin_sha = payload.get('pin_sha')
        if type(pin_sha) is not str or _PIN_SHA_RE.fullmatch(pin_sha) is None or not pin_sha.strip('0'):
            reasons.append('invalid_pin_sha')
        raw_expiry = payload.get('pin_expires_at')
        if type(raw_expiry) is not str:
            reasons.append('missing_or_invalid_pin_expiry')
        else:
            try:
                if timestamp(raw_expiry) <= evaluated_dt:
                    reasons.append('expired_pin')
            except ReceiptError:
                reasons.append('missing_or_invalid_pin_expiry')
        control = {
            'control_id': 'canary.expired_pin',
            'status': 'fail' if reasons else 'pass',
            'weight': 10,
            'required': True,
            'hard_blocker': 'stale_inventory',
        }
    elif kind == 'failed_scheduled_check':
        check_status = payload.get('check_status')
        if type(check_status) is not str:
            reasons.append('scheduled_check_unknown')
            control_status = 'unknown'
        elif check_status == 'pass':
            control_status = 'pass'
        elif check_status in ('fail', 'failed'):
            reasons.append('scheduled_check_failed')
            control_status = 'fail'
        elif check_status in ('timeout', 'error', 'blocked'):
            reasons.append('scheduled_check_blocked')
            control_status = 'blocked'
        else:
            reasons.append('scheduled_check_unknown')
            control_status = 'unknown'
        control = {
            'control_id': 'canary.failed_scheduled_check',
            'status': control_status,
            'weight': 10,
            'required': True,
            'hard_blocker': 'missing_required_gate',
        }
    else:  # false_green_snapshot
        if 'active_hard_blocker' not in payload:
            raise MetricsError('missing_active_hard_blocker')
        reported = payload.get('reported_status')
        observed = payload.get('observed_control_status')
        active_blocker = payload['active_hard_blocker']
        reported_green = (type(reported) is str and reported.strip().lower() in ('pass', 'green')) or reported is True
        if type(observed) is not str or observed not in CONTROL_STATUSES:
            reasons.append('invalid_observed_control_status')
            observed_for_card = 'unknown'
        else:
            observed_for_card = observed
        if active_blocker is not None and (type(active_blocker) is not str or active_blocker not in HARD_BLOCKERS):
            reasons.append('invalid_active_hard_blocker')
            blocker_name = 'unverified_publication_evidence'
            blocker_active = True
        elif active_blocker is not None:
            reasons.append('active_hard_blocker_present')
            blocker_name = active_blocker
            blocker_active = True
        else:
            blocker_name = 'unverified_publication_evidence'
            blocker_active = False
        if reported_green and observed_for_card != 'pass':
            reasons.append('false_green_snapshot_mismatch')
            blocker_active = True
        elif observed_for_card != 'pass':
            reasons.append('observed_control_not_passing')
        control = {
            'control_id': 'canary.false_green_snapshot',
            'status': observed_for_card,
            'weight': 10,
            'required': True,
            'hard_blocker': blocker_name,
            'blocker_active': blocker_active,
        }
    return control, reasons


def evaluate_adversarial_drift_canaries(canaries):
    """Evaluate synthetic drift canaries through the risk-weighted scorecard.

    Covers ``invalid_exception``, ``expired_pin``, ``failed_scheduled_check``, and
    ``false_green_snapshot`` scenarios deterministically without trusting clock
    state or allowing a high trend score to suppress revocation.
    """
    if not isinstance(canaries, list) or not canaries or len(canaries) > MAX_EVENTS:
        raise MetricsError('invalid_canaries')

    seen = set()
    seen_kinds = set()
    results = []
    rejected_count = 0

    for entry in canaries:
        if not isinstance(entry, dict):
            raise MetricsError('invalid_canary')
        keys = set(entry)
        if not REQUIRED_CANARY_FIELDS <= keys or not keys <= (REQUIRED_CANARY_FIELDS | OPTIONAL_CANARY_FIELDS):
            raise MetricsError('invalid_canary')

        canary_id = entry['canary_id']
        if type(canary_id) is not str or _ID_RE.fullmatch(canary_id) is None or canary_id in seen:
            raise MetricsError('invalid_or_duplicate_canary')
        seen.add(canary_id)

        kind = entry['kind']
        if type(kind) is not str or kind not in DRIFT_CANARY_KINDS:
            raise MetricsError('invalid_canary_kind')
        seen_kinds.add(kind)

        try:
            evaluated_dt = timestamp(entry['evaluated_at'])
        except ReceiptError:
            raise MetricsError('invalid_timestamp') from None

        payload = entry['payload']
        if not isinstance(payload, dict):
            raise MetricsError('invalid_canary_payload')

        trend_score = entry.get('trend_score')
        control, reasons = _evaluate_canary_case(kind, payload, evaluated_dt)
        scorecard = evaluate_risk_weighted_scorecard(
            [control], trend_score=trend_score, allow_partial_hard_blockers=True
        )
        rejected = scorecard['certification_revoked']
        if rejected:
            rejected_count += 1
        results.append({
            'canary_id': canary_id,
            'kind': kind,
            'rejected': rejected,
            'reasons': reasons,
            'certification_revoked': rejected,
            'eligible_for_certification': scorecard['eligible_for_certification'],
            'active_hard_blockers': scorecard['active_hard_blockers'],
            'trend_override_rejected': scorecard['trend_override_rejected'],
            'scorecard': scorecard,
        })

    missing_kinds = [kind for kind in DRIFT_CANARY_KINDS if kind not in seen_kinds]
    return {
        'schema_version': 1,
        'canary_count': len(results),
        'all_drift_kinds_covered': not missing_kinds,
        'missing_drift_kinds': missing_kinds,
        'rejected_count': rejected_count,
        'escaped_count': len(results) - rejected_count,
        'all_rejected': rejected_count == len(results),
        'certification_revoked': rejected_count > 0,
        'results': results,
        'certified': False,
        'input_provenance_verified': False,
        'write_authorized': False,
    }
