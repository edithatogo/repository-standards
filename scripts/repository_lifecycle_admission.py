"""Offline lifecycle advisory; inputs must be verified by the receiving owner.

This module has no provider, model, writer, or security-control authority.
It is not a live admission gate and does not authenticate approval or evidence.
"""
from dataclasses import dataclass, field
from datetime import datetime, timedelta


@dataclass(frozen=True)
class Advisory:
    disposition: str
    reason: str
    write_authorized: bool = field(default=False, init=False)
    model_authorized: bool = field(default=False, init=False)
    security_exemption: bool = field(default=False, init=False)


def _positive_id(value):
    return type(value) is int and value > 0


def _aware(value):
    return isinstance(value, datetime) and value.utcoffset() is not None


def assess(observation, approved, *, now):
    """Return a bounded advisory for a synthetic or independently verified record.

    Missing, stale, malformed, or contradictory evidence holds. Visibility and
    fork flags are observations, never a lifecycle approval. A positive result
    means only eligible for further review under existing gates.
    """
    hold = Advisory('hold', 'missing_or_inconsistent_evidence')
    if not isinstance(observation, dict) or not isinstance(approved, dict) or not _aware(now):
        return hold
    repo_id = observation.get('repository_id')
    if not _positive_id(repo_id) or not _positive_id(approved.get('repository_id')):
        return hold
    if repo_id != approved['repository_id'] or approved.get('owner_approved') is not True:
        return hold
    if observation.get('archived') is not False or observation.get('disabled') is not False:
        return hold
    observed_at = observation.get('observed_at')
    review_after = approved.get('review_after')
    if not _aware(observed_at) or not _aware(review_after):
        return hold
    if not (timedelta(0) <= now - observed_at <= timedelta(days=1)) or now >= review_after:
        return hold
    evidence = approved.get('evidence')
    if not isinstance(evidence, str) or not evidence.strip():
        return hold
    fork = observation.get('fork')
    visibility = observation.get('visibility')
    if type(fork) is not bool or fork is not approved.get('expected_fork'):
        return hold
    if visibility not in ('public', 'private', 'internal') or visibility != approved.get('expected_visibility'):
        return hold
    origin = approved.get('origin')
    # Unknown lineage is not evidence that an upstream is absent.
    if 'upstream_id' not in approved or 'upstream_id' not in observation:
        return hold
    upstream = approved['upstream_id']
    live_upstream = observation['upstream_id']
    if origin == 'fork':
        if not _positive_id(upstream) or upstream == repo_id:
            return hold
        if fork and (not _positive_id(live_upstream) or live_upstream != upstream):
            return hold
        if not fork and live_upstream is not None:
            return hold
    elif origin == 'owned':
        if fork or upstream is not None or live_upstream is not None:
            return hold
    else:
        return hold
    status = approved.get('disposition')
    if status in ('reference_only', 'retirement_candidate', 'retired'):
        return Advisory('restrict', 'owner_reviewed_lifecycle_disposition')
    if (status == 'active_owned_product' and origin == 'owned') or (
            status == 'active_development_fork' and origin == 'fork' and fork):
        return Advisory('eligible_for_review', 'active_lifecycle_disposition')
    return hold
