#!/usr/bin/env python3
"""Hermes catalogue ranking hints only; never a provider probe or admission."""

import argparse


def capability_tier(model_id: str) -> int:
    """Unvalidated name-based discovery heuristic, not a measured capability."""
    s = model_id.lower()
    if "1t" in s or "ultra-550b" in s or "large-4" in s:
        return 100
    if "k3" in s or "k2.5" in s or "480b" in s or "405b" in s or "v3.2" in s:
        return 90
    if "super" in s or "120b" in s or "pro" in s or "glm-5" in s:
        return 80
    if "35b" in s or "31b" in s or "30b" in s or "flash" in s:
        return 60
    return 40


def score_result(r: dict) -> float:
    """Rank supplied tool-call observations for discovery only, not promotion."""
    if not r.get("tool_ok"):
        return -1.0
    latency_penalty = min(r.get("elapsed_s", 30.0), 30.0) * 0.5
    return capability_tier(r["model"]) - latency_penalty


def self_test():
    checks = (
        capability_tier("mistralai/mistral-large-4-1t-a52b") == 100,
        score_result({"model": "nvidia/nemotron-3-ultra-550b-a55b", "tool_ok": True,
                      "elapsed_s": 2.0}) > 0,
        score_result({"model": "nvidia/nemotron-3-ultra-550b-a55b", "tool_ok": False,
                      "elapsed_s": 1.0}) < 0,
    )
    if not all(checks):
        raise RuntimeError("MODEL_SELF_TEST_FAILED")
    print("SELF_TEST_OK")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args(argv)
    if args.self_test:
        return self_test()
    # Existing model_candidate_review/model_role_admission own evaluation and
    # promotion. This helper has no credential, network, config or writer path.
    print("MODEL_EVALUATION_HELD: use existing F04/F06 qualification and admission")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
