"""Assess declared native-archive metadata; never establish release trust."""

from pathlib import Path
import json

import fastjsonschema

from _schema_validation import compile_schema

SCHEMA = Path(__file__).resolve().parents[1] / 'schemas/native-archive-intake-v1.schema.json'


def assess_intake(document, *, expected_context=None):
    """Assess metadata, optionally comparing caller-owned source/run/target declarations.

    Expected context must contain exactly source, run and required_targets.
    A match is declaration consistency only, never authenticated evidence.
    """
    schema = json.loads(SCHEMA.read_text(encoding='utf-8'))
    validate = compile_schema(schema)
    try:
        validate(document)
        if expected_context is not None:
            if not isinstance(expected_context, dict) or set(expected_context) != {'source', 'run', 'required_targets'}:
                raise ValueError('expected context requires source, run and required_targets')
            # Reuse the existing field contracts without changing either input.
            validate({**document, **expected_context})
    except fastjsonschema.JsonSchemaException:
        raise ValueError('invalid native archive intake metadata') from None
    # JSON Schema accepts integral floats; provider IDs and byte counts must be integers.
    integers = [document['schema_version'], document['run']['id'], document['run']['attempt']]
    integers.extend(row[key] for row in document['targets'] for key in ('artifact_id', 'archive_size_bytes'))
    if expected_context is not None:
        integers.extend(expected_context['run'][key] for key in ('id', 'attempt'))
    flags = ('publish_authorized', 'write_authorized', 'hosted_attestation_verified')
    if any(type(value) is not int for value in integers) or any(document[key] is not False for key in flags):
        raise ValueError('invalid native archive intake metadata types')
    required = set(document['required_targets'])
    if expected_context is not None and (
        document['source'] != expected_context['source']
        or document['run'] != expected_context['run']
        or required != set(expected_context['required_targets'])
    ):
        raise ValueError('native archive intake context mismatch')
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
