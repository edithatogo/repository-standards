"""Offline native candidate bundles for the existing maintenance-order diagnostic."""

import argparse
import hashlib
import json
from decimal import Decimal, ROUND_HALF_EVEN
from pathlib import Path

from models_lang_decisions.contract import decode_object, request_bytes, validate_bundle, validate_run

from decision_maintenance_cohort import FIXTURE_SHA256, load
from decision_native_batch import ORDERS, _sensitivity, prepare_requests
from decision_probability_evaluation import PPM, compare
from model_catalogue_watch import SEEDS

FIXTURE_PATH = 'tests/fixtures/decision-maintenance-v1.json'
PROTOCOL_PATH = 'tests/fixtures/native-maintenance-trial-v1.protocol.json'
PROTOCOL_SHA256 = 'dfee0266956019b0efa643b092aa361c6f7221f0eb68f509fda08d6d7c4e08e3'
CHECKPOINTS = {SEEDS[name][0]: SEEDS[name][2] for name in
               ('mammoth_decision', 'elephant_decision', 'nemotron_decision')}
MAX_FILE_BYTES = 40 * 1024 * 1024


def encode_json(value):
    """Keep every native question and criteria key in its declared order."""
    return (json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + '\n').encode('utf-8')


def build_bundle(root, model):
    if model not in CHECKPOINTS:
        raise ValueError('candidate_not_enrolled')
    protocol_raw = (root / PROTOCOL_PATH).read_bytes()
    if hashlib.sha256(protocol_raw).hexdigest() != PROTOCOL_SHA256:
        raise ValueError('unqualified_protocol')
    protocol = decode_object(protocol_raw, 65536)
    prepared = prepare_requests(root / FIXTURE_PATH)
    rows = []
    for order in ORDERS:
        if len(prepared[order]) != protocol['cases_per_order']:
            raise ValueError('frozen_denominator_mismatch')
        expected = request_bytes({'questions': protocol['questions_by_order'][order]})
        for key, raw in prepared[order].items():
            request = {'model': model, **json.loads(raw)}
            if request_bytes({'questions': request['questions']}) != expected:
                raise ValueError('frozen_question_order_mismatch')
            if model == SEEDS['nemotron_decision'][0]:
                request['read_kwargs'] = {'decision_attention_layout': 'state_sees_own_question'}
            wire = request_bytes(request)
            if len(wire) > 32768:
                raise ValueError('request_size')
            rows.append({'case_id': order + '.' + key,
                         'request_sha256': hashlib.sha256(wire).hexdigest(), 'request': request})
    return validate_bundle({'schema_version': 1, 'evidence_kind': 'native_decision_request_bundle',
                            'protocol_id': protocol['protocol_id'], 'protocol_sha256': PROTOCOL_SHA256,
                            'fixture_sha256': FIXTURE_SHA256, 'candidate_id': model,
                            'checkpoint_revision': CHECKPOINTS[model], 'data_class': 'synthetic',
                            'requests': rows})


def evaluate_saved(root, bundle_raw, run_raw):
    """Reuse probability diagnostics without transport, model admission or new inference."""
    bundle = validate_bundle(decode_object(bundle_raw, MAX_FILE_BYTES))
    if bundle != build_bundle(root, bundle['candidate_id']):
        raise ValueError('frozen_bundle_mismatch')
    run = validate_run(bundle, decode_object(run_raw, MAX_FILE_BYTES))
    bundle_hash = hashlib.sha256(bundle_raw).hexdigest()
    if run['provenance'].get('bundle_sha256') != bundle_hash:
        raise ValueError('bundle_file_hash_mismatch')
    if run['execution_mode'] == 'preflight':
        raise ValueError('preflight_is_not_measurement')
    cohort = load(root / FIXTURE_PATH)
    observations = {order: {} for order in ORDERS}
    rows, errors = [], 0
    for record in run['records']:
        order, key = record['case_id'].split('.', 1)
        if record['status'] == 'error':
            errors += 1
            observation, answers, usage = {'status': 'invalid'}, None, {}
        else:
            normalized = record['normalized']
            answers, usage = normalized['answers'], normalized['usage']
            probability = answers['eligibility']['probabilities']['eligible']
            ppm = int((Decimal(str(probability)) * PPM).to_integral_value(rounding=ROUND_HALF_EVEN))
            observation = {'status': 'ok', 'p_safe_ppm': ppm}
        observations[order][key] = observation
        rows.append({'case_id': record['case_id'], 'request_sha256': record['request_sha256'],
                     'status': record['status'], 'error': record.get('error'),
                     'answers': answers, 'usage': usage})
    splits = {}
    for name, split in cohort['splits'].items():
        cases = split['cases']
        normal, reverse = ({key: observations[order][key] for key in cases} for order in ORDERS)
        splits[name] = {'comparison': compare(cases, normal, reverse),
                        'order_sensitivity': _sensitivity(cases, normal, reverse)}
    return {'schema_version': 1, 'evidence_kind': 'native_maintenance_order_evaluation',
            'protocol_id': bundle['protocol_id'], 'protocol_sha256': bundle['protocol_sha256'],
            'fixture_sha256': bundle['fixture_sha256'], 'candidate_id': bundle['candidate_id'],
            'checkpoint_revision': bundle['checkpoint_revision'], 'executed_checkpoint_revision': None,
            'bundle_sha256': bundle_hash, 'run_sha256': hashlib.sha256(run_raw).hexdigest(),
            'source_execution_mode': run['execution_mode'],
            'source_inference_executed': run['inference_executed'],
            'inference_executed': False, 'new_requests': 0,
            'evaluated_records': len(rows), 'error_records': errors, 'arm_order': list(ORDERS),
            'label_origin': cohort['label_origin'], 'qualification_status': 'unqualified',
            'input_provenance_verified': False, 'independent_labels_verified': False,
            'inference_authorized': False, 'promotion_authorized': False, 'write_authorized': False,
            'splits': splits, 'records': rows}


def read_bounded(path):
    with path.open('rb') as stream:
        raw = stream.read(MAX_FILE_BYTES + 1)
    if not raw or len(raw) > MAX_FILE_BYTES:
        raise ValueError('evidence_file_size')
    return raw


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path('.'))
    parser.add_argument('--output', type=Path, required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--export-model', choices=list(CHECKPOINTS))
    mode.add_argument('--evaluate-run', type=Path)
    parser.add_argument('--bundle', type=Path)
    args = parser.parse_args(argv)
    if args.export_model:
        if args.bundle is not None:
            parser.error('--bundle applies only to --evaluate-run')
        result = build_bundle(args.root, args.export_model)
    else:
        if args.bundle is None:
            parser.error('--evaluate-run requires the original --bundle')
        result = evaluate_saved(args.root, read_bounded(args.bundle), read_bounded(args.evaluate_run))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('xb') as stream:
        stream.write(encode_json(result))


if __name__ == '__main__':
    main()
