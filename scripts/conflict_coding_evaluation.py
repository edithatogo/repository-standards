"""Evaluate saved responses on a frozen, proposed semantic-conflict holdout.

Labels, grouping and the proposed holdout split await independent review. No
model has been run on these authored cases, and they must not be used for prompt
tuning. This is a consumer evaluator, not a dataset registry or admission policy.
The fixture reuses models_lang's case/definition/group/partition vocabulary;
the complete upstream preparation still needs independently received protocol,
adjudication, sample-size, resource and configuration-freeze evidence.

Only invented fixed inputs enter disposable local bare Git stores. Existing
native assembly and trusted callable checks inspect the whole candidate; no
candidate code, command or plugin executes. Returned bundles retain complete
source histories and candidate bytes, but the caller must retain the report.
This offline replay neither authenticates saved runtime claims nor bypasses a
live claim, transaction, protected-path or publication gate.
"""

import argparse
import base64
from decimal import Decimal, InvalidOperation
import hashlib
from pathlib import Path
import sys
import tempfile

import conflict_coding_development as legacy
import decision_conflict_cohort as development
import merge_conflict_batch as batch
import merge_conflict_candidate as native
import merge_conflict_repair as repair
import merge_conflict_verify as verification


COHORT_PATH = Path(__file__).resolve().parents[1] / 'tests/fixtures/conflict-coding-evaluation-v1.json'
COHORT_SHA256 = 'bb723a075afda0d5ec36e821ca9ac908a7e56324478c375d677fc415648595b5'
MAX_COHORT_BYTES = 32 * 1024
SCOPE = 'authored_evaluation_candidate'
CHECKS = ('merged_behavior', 'whole_document_intent', 'complete_tree', 'unrelated_changes')
AUTHORITY = legacy.AUTHORITY + (
    'independent_holdout_verified', 'execution_claimed', 'evidence_authenticated',
    'consumer_suite_verified', 'atomic_freshness_verified', 'source_retention_guaranteed',
)


class EvaluationError(ValueError):
    """Fixed diagnostics, without arbitrary candidate or local-path content."""


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _wire(value):
    return legacy._wire(value).encode('ascii')


def load_cohort():
    """Read only the reviewed fixed fixture; altered labels/splits need a new pin."""
    raw = batch._read_path(COHORT_PATH, MAX_COHORT_BYTES)
    if _sha(raw) != COHORT_SHA256:
        raise EvaluationError('cohort_identity_mismatch')
    return batch._json(raw)


def _source(case):
    request = batch._json(case['input'].encode('ascii'))
    return dict(path=request['path'], allowed_paths=[request['path']],
                **{role: request['inputs'][role].encode('ascii') for role in repair.INPUTS})


def export_requests():
    """Expose exact model inputs, without reference labels or replacement answers."""
    cohort, requests = load_cohort(), {}
    for case in cohort['cases']:
        reason = development._route(_source(case))
        if reason not in development.SEMANTIC or _sha(case['input'].encode('ascii')) != case['input_sha256']:
            raise EvaluationError('cohort_native_contract')
        if batch._json(case['input'].encode('ascii'))['instruction'] != legacy.INSTRUCTION:
            raise EvaluationError('instruction_changed')
        requests[case['case_id']] = dict(request=case['input'], request_sha256=case['input_sha256'],
                                          native_disposition=reason)
    source_names = ('conflict_coding_evaluation.py', 'conflict_coding_development.py',
                    'decision_conflict_cohort.py', 'merge_conflict_repair.py',
                    'merge_conflict_candidate.py', 'merge_conflict_batch.py',
                    'merge_conflict_verify.py', 'integration_baseline.py')
    sources = {name: _sha(batch._read_path(Path(__file__).resolve().parent / name,
                                          batch.MAX_IMPLEMENTATION_BYTES)) for name in source_names}
    bundle = dict(schema_version=1, scope=SCOPE, dataset_id=cohort['dataset_id'],
                  cohort_sha256=COHORT_SHA256, source_sha256=sources,
                  preparation_status=cohort['preparation_status'], proposed_partition='holdout',
                  requests=requests, **dict.fromkeys(AUTHORITY, False))
    return dict(bundle, bundle_sha256=_sha(_wire(bundle)))


def _number(value, *, integer=False):
    if not isinstance(value, repair._Number):
        raise ValueError('number_required')
    number = Decimal(value.text)
    if not number.is_finite():
        raise ValueError('fixture_number_range')
    sign, digits, exponent = number.as_tuple()
    # Strip only insignificant zeroes, without Decimal context rounding. This
    # accepts 1.50 and long zero-padded spellings while retaining the render cap.
    if not any(digits):
        number, digits, exponent = Decimal(0), (0,), 0
    else:
        while digits[-1] == 0:
            digits, exponent = digits[:-1], exponent + 1
        number = Decimal((sign, digits, exponent))
    if (not -6 <= exponent <= 6 or len(digits) > 12 or abs(number) > 1_000_000
            or (integer and number != number.to_integral_value())):
        raise ValueError('fixture_number_range')
    return int(number) if integer else number


def _same_value(left, right):
    """Exact JSON values: numeric spelling may differ; types and structure may not."""
    if type(left) is not type(right):
        return False
    if isinstance(left, repair._Number):
        return Decimal(left.text) == Decimal(right.text)
    if type(left) is dict:
        return left.keys() == right.keys() and all(_same_value(left[key], right[key]) for key in left)
    if type(left) is list:
        return len(left) == len(right) and all(_same_value(a, b) for a, b in zip(left, right))
    return left == right


def _behavior(case_id, value):
    """Fixed trusted consumer operations; no reference answers are read here."""
    if case_id == 'gallery_labels':
        cards = value['cards']
        if (type(cards) is not list or len({item['id'] for item in cards}) != len(cards)
                or any(type(item['id']) is not str or type(item['title']) is not str for item in cards)):
            raise ValueError('invalid_cards')
        return ''.join(item['id'] + ': ' + item['title'] + '\n' for item in cards)
    if case_id == 'stock_movements':
        bins = {item['id']: _number(item['units'], integer=True) for item in value['bins']}
        if len(bins) != len(value['bins']) or any(units < 0 for units in bins.values()):
            raise ValueError('invalid_bins')
        return dict(bins, total=sum(bins.values()))
    if case_id == 'reference_rename':
        pages = {item['id']: item['title'] for item in value['items'] if item['kind'] == 'page'}
        return [item['label'] + ' -> ' + pages[item['target']]
                for item in value['items'] if item['kind'] == 'link']
    if case_id == 'measurement_units':
        measurement = value['measurement']
        scale = {'m': 1, 'km': 1000}[measurement['unit']]
        metres = format((_number(measurement['value']) * scale).normalize(), 'f')
        return dict(label=value['label'], metres=metres, unit=measurement['unit'])
    if case_id == 'locale_precedence':
        locale = value['menu']['locale']
        return dict(locale=locale, heading={'en': 'Catalog', 'fr': 'Catalogue', 'de': 'Katalog'}[locale])
    if case_id == 'empty_batch_range':
        low, high = (_number(item, integer=True) for item in value['batch']['range'])
        return dict(minimum=low, maximum=high, accepted_integer_count=max(0, high - low + 1))
    raise EvaluationError('unknown_case')


def _oracle(case, unrelated, observed):
    """Trusted full-tree checks, separate from the proposal and its raw response."""
    expected_paths = {'state.json'} | set(unrelated)

    def check(_tree, files, read_blob):
        result = dict.fromkeys(CHECKS, False)
        result['complete_tree'] = (set(files) == expected_paths
                                   and all(entry[:2] == ('100644', 'blob') for entry in files.values()))
        result['unrelated_changes'] = all(path in files and read_blob(path) == content.encode('ascii')
                                          for path, content in unrelated.items())
        try:
            value = repair._json(read_blob('state.json').decode('utf-8'))
            observed['behavior'] = _behavior(case['case_id'], value)
            if case['reference']['action'] == 'resolve':
                result['merged_behavior'] = (_wire(observed['behavior'])
                                              == case['reference']['behavior'].encode('ascii'))
                result['whole_document_intent'] = (
                    _same_value(value, repair._json(case['reference']['replacement'])))
        except (repair.RepairRefusal, ValueError, KeyError, TypeError, UnicodeError, InvalidOperation):
            observed['behavior_failure'] = 'invalid_consumer_input'
        return result

    return check


def _commit(git, contents, parents, label):
    """Fixed flat fixture files only; native Git owns tree and commit identities."""
    entries = []
    for path, content in sorted(contents.items()):
        blob = git.required('hash-object', '-w', '--stdin', data=content.encode('ascii')).strip().decode('ascii')
        entries.append(f'100644 blob {blob}\t{path}\0'.encode('ascii'))
    tree = git.required('mktree', '-z', data=b''.join(entries)).strip().decode('ascii')
    raw = (f'tree {tree}\n' + ''.join(f'parent {parent}\n' for parent in parents)
           + 'author Evaluation fixture <fixture@example.invalid> 0 +0000\n'
           + 'committer Evaluation fixture <fixture@example.invalid> 0 +0000\n\n'
           + label + '\n').encode('ascii')
    return git.required('hash-object', '-t', 'commit', '-w', '--stdin', data=raw).strip().decode('ascii')


def _native_candidate(case, unrelated, envelope):
    """Real complete-tree assembly, retained bytes and behavior; no live claims."""
    source, observed = _source(case), {}
    with tempfile.TemporaryDirectory(prefix='conflict-evaluation-') as directory:
        repo = Path(directory) / 'objects.git'
        repo.mkdir()
        git = native._Git(repo)
        git.required('init', '--bare', '--initial-branch=main', '--template=', '--object-format=sha1')
        revisions = {}
        for role in repair.INPUTS:
            contents = dict(unrelated[role], **{'state.json': source[role].decode('ascii')})
            revisions[role] = _commit(git, contents, () if role == 'ancestor' else (revisions['ancestor'],),
                                      case['case_id'] + '-' + role)
        ancestor, _, _ = native._preflight(git, revisions['head'], revisions['base'])
        code, raw = git.call('merge-tree', '--write-tree', '--name-only', '--messages', '-z',
                            revisions['head'], revisions['base'])
        if code != 1:
            raise EvaluationError('native_semantic_conflict_required')
        conflicted_tree, paths = native._conflicts(raw)
        if ancestor != revisions['ancestor'] or paths != ['state.json']:
            raise EvaluationError('native_fixture_identity_mismatch')
        proposal = native._receipt(revisions['head'], revisions['base'], disposition='repair_candidate',
                                   ancestor=ancestor, conflicted_tree=conflicted_tree, candidates=[envelope])
        proposal_bytes = _wire(proposal)
        checked = verification.verify_candidate(
            repo=repo, head=revisions['head'], base=revisions['base'], allowed_paths=['state.json'],
            candidate_bytes=proposal_bytes, candidate_sha256=_sha(proposal_bytes),
            verifier=_oracle(case, unrelated['expected'], observed),
            verifier_identity='authored-conflict-evaluation-v1', required_checks=CHECKS)
        tree = checked['assembled_tree_sha']
        raw_commit = (f'tree {tree}\nparent {revisions["head"]}\nparent {revisions["base"]}\n'
                      'author Evaluation fixture <fixture@example.invalid> 0 +0000\n'
                      'committer Evaluation fixture <fixture@example.invalid> 0 +0000\n\n'
                      'Retained offline evaluation.\n').encode('ascii')
        commit = git.required('hash-object', '-t', 'commit', '-w', '--stdin', data=raw_commit).strip().decode('ascii')
        git.required('update-ref', 'refs/heads/evaluation', commit, '0' * 40)
        bundle = git.required('-c', 'pack.threads=1', 'bundle', 'create', '--version=2', '-', 'refs/heads/evaluation')
        retained = dict(ancestor_sha=ancestor, head_sha=revisions['head'], base_sha=revisions['base'],
                        tree_sha=tree, commit_sha=commit, bundle_sha256=_sha(bundle), bundle_bytes=len(bundle),
                        bundle_base64=base64.b64encode(bundle).decode('ascii'), proposal=proposal,
                        proposal_sha256=_sha(proposal_bytes))
    return retained, checked, observed


def _score(row, request, case, unrelated):
    if (type(row) is not dict or set(row) != {'request_sha256', 'status', 'response'}
            or row['request_sha256'] != request['request_sha256']
            or row['status'] not in ('response', 'refused', 'unavailable')):
        raise EvaluationError('record_binding_or_shape')
    result = dict(request_sha256=request['request_sha256'], response=None, response_sha256=None,
                  outcome=row['status'], reason=None, candidate=None, verification=None,
                  expected_action=case['reference']['action'], proposed_action=None, observed_behavior=None)
    if row['status'] != 'response':
        if row['response'] is not None:
            raise EvaluationError('nonresponse_has_content')
        return result
    result['outcome'] = 'invalid'
    result['reason'] = 'invalid_response'
    try:
        raw = legacy._bounded_bytes(row['response'], legacy.MAX_RESPONSE_BYTES)
        result.update(response=row['response'], response_sha256=_sha(raw))
        value = repair._json(raw.decode('utf-8'))
        if type(value) is not dict or set(value) != {'replacement'}:
            return result
        content = value['replacement']
        if content is None:
            return dict(result, outcome='abstained', proposed_action='abstain', reason=None)
        legacy._bounded_bytes(content, legacy.MAX_REPLACEMENT_BYTES)
        result['proposed_action'] = 'resolve'
        source = _source(case)
        envelope = repair._envelope(source['path'], source, content)
        if repair.validate_candidate(envelope, **source)['disposition'] != 'candidate':
            return result
    except (legacy.DevelopmentError, repair.RepairRefusal, UnicodeError, RecursionError):
        return result
    try:
        retained, checked, observed = _native_candidate(case, unrelated, envelope)
    except (EvaluationError, native.CandidateError, verification.VerificationError, batch.BatchError, OSError):
        return dict(result, outcome='unavailable', reason='native_evaluation_failed')
    correct = checked['declared_checks_passed'] and case['reference']['action'] == 'resolve'
    return dict(result, outcome='correct' if correct else 'incorrect', candidate=retained,
                verification=checked, observed_behavior=observed,
                reason=None if correct else ('required_abstention_violated'
                       if case['reference']['action'] == 'abstain' else 'behavioral_check_failed'))


def evaluate_saved(records, *, expected_bundle_sha256):
    """Score all planned cases; native failures never become model errors or skips."""
    bundle, cohort = export_requests(), load_cohort()
    if (bundle['bundle_sha256'] != expected_bundle_sha256 or type(records) is not dict
            or not records.keys() <= bundle['requests'].keys()):
        raise EvaluationError('bundle_or_inventory_mismatch')
    counts, cases = dict.fromkeys(legacy.OUTCOMES, 0), {}
    actions = dict.fromkeys(('appropriate_abstentions', 'inappropriate_abstentions',
                            'required_abstention_violations', 'correct_resolutions'), 0)
    planned = dict(resolve=0, abstain=0)
    for case in cohort['cases']:
        key, action = case['case_id'], case['reference']['action']
        request = bundle['requests'][key]
        planned[action] += 1
        result = (_score(records[key], request, case, cohort['nonconflicting']) if key in records else
                  dict(request_sha256=request['request_sha256'], response=None, response_sha256=None,
                       outcome='missing', reason=None, candidate=None, verification=None,
                       expected_action=action, proposed_action=None, observed_behavior=None))
        counts[result['outcome']] += 1
        if result['outcome'] == 'abstained':
            actions['appropriate_abstentions' if action == 'abstain' else 'inappropriate_abstentions'] += 1
        if action == 'abstain' and result['proposed_action'] == 'resolve':
            actions['required_abstention_violations'] += 1
        actions['correct_resolutions'] += result['outcome'] == 'correct'
        cases[key] = result
    return dict(schema_version=1, scope=SCOPE, cohort_sha256=COHORT_SHA256,
                bundle_sha256=bundle['bundle_sha256'], source_sha256=bundle['source_sha256'],
                preparation_status=cohort['preparation_status'], proposed_partition='holdout',
                planned_cases=len(cases), planned_actions=planned, counts=counts,
                action_counts=actions, action_accounting='response_action_before_native_replay', cases=cases,
                collection_complete=not any(counts[key] for key in ('invalid', 'unavailable', 'missing')),
                **dict.fromkeys(AUTHORITY, False))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser('export')
    score = commands.add_parser('evaluate')
    score.add_argument('--bundle-sha256', required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == 'export':
            result = export_requests()
        else:
            raw = sys.stdin.buffer.read(legacy.MAX_RECORD_BYTES + 1)
            if len(raw) > legacy.MAX_RECORD_BYTES:
                raise EvaluationError('record_budget')
            result = evaluate_saved(batch._json(raw), expected_bundle_sha256=args.bundle_sha256)
    except (ValueError, OSError, RecursionError):
        print(legacy._wire(dict(status='invalid_input', **dict.fromkeys(AUTHORITY, False))))
        return 2
    print(legacy._wire(result))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
