"""Assess declared native-archive metadata; never establish release trust."""

from pathlib import Path
import json

from jsonschema import Draft202012Validator, ValidationError

SCHEMA = Path(__file__).resolve().parents[1] / 'schemas/native-archive-intake-v1.schema.json'


def assess_intake(document):
    """Return missing references and a held verdict for metadata only."""
    schema = json.loads(SCHEMA.read_text(encoding='utf-8'))
    try:
        Draft202012Validator(schema).validate(document)
    except ValidationError as error:
        raise ValueError('invalid native archive intake metadata') from error
    required = set(document['required_targets'])
    records = document['targets']
    targets = {row['target'] for row in records}
    artifacts = {row['artifact_id'] for row in records}
    if len(targets) != len(records) or len(artifacts) != len(records):
        raise ValueError('duplicate target or artifact reference')
    if not targets <= required:
        raise ValueError('unexpected target reference')
    return {
        'evidence_class': 'declared_metadata_only',
        'missing_targets': sorted(required - targets),
        'inventory_pending': sorted(row['target'] for row in records if row['inventory_sha256'] is None),
        'target_contract_pending': sorted(row['target'] for row in records if row['target_contract_sha256'] is None),
        'disposition': 'held',
        'publish_authorized': False,
        'write_authorized': False,
        'hosted_attestation_verified': False,
    }
