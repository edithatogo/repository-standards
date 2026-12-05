"""Frozen public development diagnostic; no network, tools or model execution."""

import hashlib
import json
from pathlib import Path

FIXTURE_SHA256 = '3926b4c6695f326f1b809ef993fc88af1154d5bd4fdae6f1ba3c49de414c7257'
MAX_BYTES = 65536


class CohortError(ValueError):
    """Fixed reason code, never source content."""


def load(path):
    """Read the exact frozen fixture; keep labels and input views distinct."""
    with Path(path).open('rb') as stream:
        raw = stream.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES or hashlib.sha256(raw).hexdigest() != FIXTURE_SHA256:
        raise CohortError('fixture_identity')
    fixture = json.loads(raw)
    splits = {name: {'cases': {}, 'payloads': {}} for name in ('development', 'diagnostic')}
    for group in fixture['groups']:
        split = splits[group['split']]
        for i, row in enumerate(group['cases'], 1):
            key = f"{group['family']}.{i}"
            split['cases'][key] = {'task': group['task'], 'truth': row['truth']}
            split['payloads'][key] = {'rule': group['rule'], 'evidence': row['evidence'],
                                      'proposal': row['proposal'],
                                      'question': 'Under the supplied rule, is the proposed advisory action eligible?',
                                      'options': ['eligible', 'ineligible']}
    return {'schema_version': 1, 'scope': 'synthetic', 'fixture_sha256': FIXTURE_SHA256,
            'label_origin': 'author_constructed_not_independently_adjudicated',
            'splits': splits, 'independent_labels_verified': False, 'model_executed': False,
            'promotion_authorized': False, 'write_authorized': False}
