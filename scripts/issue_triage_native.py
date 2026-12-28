"""Saved native mixed-primitive issue triage; no transport, model or admission.

Expected identities are declarations supplied by the caller, not observations
of executed weights or runtime. The existing synthetic snapshot and advisory
policy remain authoritative. The shared native contract normalizes responses.
"""

import argparse
import hashlib
import json
import re
from decimal import Decimal, ROUND_FLOOR, localcontext
from pathlib import Path

from models_lang_decisions.contract import (
    MAX_RESPONSE_BYTES, SCORE_SEMANTICS, ContractError, canonical_bytes, decode_object,
    normalize_response, request_bytes, validate_request,
)

from decision_systemone import PPM
from issue_triage import _prepare_context, _recommend_report, _result

MAX_SNAPSHOT_BYTES = 131072
MAX_SAVED_RESPONSE_BYTES = MAX_RESPONSE_BYTES + 8192
IDENTITY_FIELDS = {"model_id", "model_alias", "checkpoint_revision", "runtime_sha256"}
SAVED_FIELDS = {"schema_version", "evidence_kind", "identity", "request_sha256",
                "snapshot_sha256", "policy_sha256", "response"}
BINDING_FIELDS = ("request_sha256", "snapshot_sha256", "policy_sha256")


def _native(result, **extra):
    return {**result, **extra, "decision_format": "native_saved_response",
            "qualification_status": "unqualified", "model_calls": 0,
            "model_executed": False, "inference_executed": False,
            "identity_verified": False, "input_provenance_verified": False,
            "inference_authorized": False, "promotion_authorized": False,
            "write_authorized": False, "close_authorized": False}


def _valid_identity(identity):
    if (type(identity) is not dict
            or set(identity) not in (IDENTITY_FIELDS, IDENTITY_FIELDS | {"score_semantics"})
            or not all(type(value) is str for value in identity.values())
            or identity.get("score_semantics", "expectation") not in SCORE_SEMANTICS
            or not re.fullmatch(r"[0-9a-f]{40}", identity["checkpoint_revision"])
            or not re.fullmatch(r"[0-9a-f]{64}", identity["runtime_sha256"])):
        return False
    # Read existing source pins only after deterministic/synthetic gates. This
    # extends no catalogue, CUDA admission, CPU qualification or runtime owner.
    from decision_asset_preflight import MODEL_ID, REVISION
    from decision_candidate_trial import CHECKPOINTS
    from decision_cpu_probe import MODEL_ALIAS

    if identity["model_id"] == MODEL_ID:
        return identity["model_alias"] == MODEL_ALIAS and identity["checkpoint_revision"] == REVISION
    return (identity.get("score_semantics", "expectation") == "expectation"
            and identity["model_id"] in CHECKPOINTS
            and identity["model_alias"] == identity["model_id"]
            and identity["checkpoint_revision"] == CHECKPOINTS[identity["model_id"]])


def prepare(snapshot, *, identity):
    """Export the existing 11 plus candidate questions using the native wire.

    Every model alias is explicit and associated with an existing checkpoint
    source. runtime_sha256 is a caller-supplied expected runtime record digest,
    never an authenticated runtime qualification. No assets are read or run.
    An explicit score_semantics binds a version-2 saved-envelope profile;
    the four-field identity retains version-1 expectation semantics.
    """
    context = _prepare_context(snapshot)
    if context["disposition"] != "fixture_residual":
        return _native(context)
    if not _valid_identity(identity):
        return _native(_result("hold", "invalid_native_identity", max_fixture_requests=0))
    from model_catalogue_watch import SEEDS

    request = {"model": identity["model_alias"], "state": context["state"],
               "questions": context["questions"]}
    if identity["model_id"] == SEEDS["nemotron_decision"][0]:
        request["read_kwargs"] = {"decision_attention_layout": "state_sees_own_question"}
    try:
        validate_request(request)
        wire = request_bytes(request)
    except ContractError:
        return _native(_result("hold", "invalid_native_request", max_fixture_requests=0))
    result = {key: value for key, value in context.items() if key not in ("state", "questions")}
    return _native(result, request=request, request_sha256=hashlib.sha256(wire).hexdigest(),
                   native_identity=dict(identity),
                   native_identity_sha256=hashlib.sha256(canonical_bytes(identity)).hexdigest())


def _evidence(prepared):
    return {key: prepared[key] for key in (*BINDING_FIELDS, "native_identity", "native_identity_sha256")}


def _projection(answers):
    """Keep exact winner/tie semantics; use floor ppm only for existing policy."""
    result = {}
    with localcontext() as context:
        context.prec = 96
        for key, answer in answers.items():
            probabilities = answer["probabilities"]
            if answer["type"] == "noul":
                # The normalized false value uses binary-float subtraction,
                # which can round across an existing floor-ppm policy gate.
                # Derive only the policy complement from the actual noul;
                # retain the original native observation unchanged in evidence.
                true_probability = Decimal(str(answer["noul"]))
                probabilities = {"true": true_probability, "false": Decimal(1) - true_probability}
            winners = [option for option, value in probabilities.items()
                       if value == max(probabilities.values())]
            # The shared contract admits a near-argmax within its numerical
            # tolerance. Preserve that observation, but do not silently turn
            # its declared choice into a different triage classification.
            if answer["type"] == "choice" and answer["choice"] not in winners:
                return None
            result[key] = {
                "type": answer["type"], "winner": winners[0] if len(winners) == 1 else None,
                "probabilities_ppm": {
                    option: int((Decimal(str(value)) * PPM).to_integral_value(rounding=ROUND_FLOOR))
                    for option, value in probabilities.items()
                },
            }
    return result


def recommend(snapshot, fresh_snapshot, saved_response, *, identity):
    """Recompute native triage from a bounded saved response, without inference.

    response_sha256 hashes the canonical decoded response object; it is not a
    claim about original HTTP bytes. saved_response_sha256 hashes the complete
    supplied envelope bytes. Original response fields, normalized probabilities,
    provider confidence and reported usage remain separate from policy routing.
    """
    prepared = prepare(snapshot, identity=identity)
    if prepared["disposition"] != "fixture_residual":
        return prepared
    evidence = _evidence(prepared)
    fresh = _prepare_context(fresh_snapshot)
    if (fresh.get("snapshot_sha256") != prepared["snapshot_sha256"]
            or fresh.get("policy_sha256") != prepared["policy_sha256"]):
        return _native(_result("hold", "stale_snapshot"), **evidence)
    if type(saved_response) is not bytes or not 0 < len(saved_response) <= MAX_SAVED_RESPONSE_BYTES:
        return _native(_result("hold", "invalid_native_response"), **evidence)
    evidence["saved_response_sha256"] = hashlib.sha256(saved_response).hexdigest()
    expected_schema = 2 if "score_semantics" in prepared["native_identity"] else 1
    try:
        saved = decode_object(saved_response, MAX_SAVED_RESPONSE_BYTES)
        if (set(saved) != SAVED_FIELDS or type(saved["schema_version"]) is not int
                or saved["schema_version"] != expected_schema
                or saved["evidence_kind"] != "native_issue_triage_response"
                or type(saved["response"]) is not dict):
            raise ContractError("invalid_saved_envelope")
    except (ContractError, TypeError, ValueError):
        return _native(_result("hold", "invalid_native_response"), **evidence)
    if saved["identity"] != prepared["native_identity"]:
        return _native(_result("hold", "native_identity_mismatch"), **evidence)
    if any(saved[key] != prepared[key] for key in BINDING_FIELDS):
        return _native(_result("hold", "native_binding_mismatch"), **evidence)
    evidence.update(source_response=saved["response"],
                    response_sha256=hashlib.sha256(canonical_bytes(saved["response"])).hexdigest(),
                    response_digest_kind="canonical_native_response_object")
    try:
        normalized = normalize_response(
            prepared["request"], saved["response"],
            score_semantics=prepared["native_identity"].get("score_semantics", "expectation"),
        )
    except ContractError:
        return _native(_result("hold", "invalid_native_response"), **evidence)
    evidence.update(native_answers=normalized["answers"], native_usage=normalized["usage"])
    projected = _projection(normalized["answers"])
    if projected is None:
        return _native(_result("hold", "native_choice_not_exact_argmax"), **evidence)
    report = {"model": normalized["model"], "answers": projected,
              "request_sha256": prepared["request_sha256"], "response_sha256": evidence["response_sha256"]}
    return _native(_recommend_report(snapshot, prepared, report), **evidence)


def _read(path, limit):
    try:
        with Path(path).open("rb") as stream:
            raw = stream.read(limit + 1)
    except OSError:
        raise ContractError("unreadable_input") from None
    if not 0 < len(raw) <= limit:
        raise ContractError("invalid_input_size")
    return raw


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("prepare", "evaluate"):
        command = commands.add_parser(name)
        command.add_argument("--snapshot", required=True)
        command.add_argument("--identity", required=True)
        if name == "evaluate":
            command.add_argument("--fresh-snapshot", required=True)
            command.add_argument("--saved-response", required=True)
    args = parser.parse_args(argv)
    try:
        snapshot = decode_object(_read(args.snapshot, MAX_SNAPSHOT_BYTES), MAX_SNAPSHOT_BYTES)
        gate = _prepare_context(snapshot)
        if gate["disposition"] != "fixture_residual":
            result = _native(gate)
        else:
            identity = decode_object(_read(args.identity, 8192), 8192)
            if args.command == "prepare":
                result = prepare(snapshot, identity=identity)
            else:
                fresh = decode_object(_read(args.fresh_snapshot, MAX_SNAPSHOT_BYTES), MAX_SNAPSHOT_BYTES)
                result = recommend(snapshot, fresh, _read(args.saved_response, MAX_SAVED_RESPONSE_BYTES),
                                   identity=identity)
    except (ContractError, ValueError):
        result = _native(_result("hold", "invalid_input"))
    # Preserve nested question/option insertion order so the exported native
    # request remains identical to its request_sha256 after JSON roundtrip.
    print(json.dumps(result, ensure_ascii=False, allow_nan=False))
    return 2 if result["disposition"] == "hold" else 0


if __name__ == "__main__":
    raise SystemExit(main())
