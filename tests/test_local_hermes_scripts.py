from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parents[1] / "scripts"


def _load(name: str):
    sys.path.insert(0, str(SCRIPTS_DIR))
    spec = importlib.util.spec_from_file_location(name, SCRIPTS_DIR / f"{name}.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_local_reconcile_routing_and_priority():
    mod = _load("local_reconcile")
    assert (
        mod.pr_priority(
            {"number": 9, "title": "bump"}, ["chore"], "edithatogo/careops"
        )[0]
        == 0
    )
    assert (
        mod.pr_priority(
            {"number": 1, "title": "fix"}, ["security"], "edithatogo/other"
        )[0]
        == 1
    )
    assert (
        mod.is_windows_pr(
            {"title": "Add Power BI pipeline", "headRefName": "codex/pbip"}
        )
        is True
    )
    assert (
        mod.is_windows_pr({"title": "Update ruff", "headRefName": "chore/ruff"})
        is False
    )
    st = {
        "items": {},
        "rule_stats": {
            "lockfile_regen": {"ok": 5, "fail": 1},
            "clean_merge": {"ok": 1, "fail": 3},
        },
    }
    assert mod.ranked_rules(st)[0] == "lockfile_regen"
    assert mod.should_skip(st, "r#1", "a" * 40, [mod.PEER_CLAIM]) == (
        True,
        "claimed_by_peer",
    )


def test_repo_hygiene_audit_scoring():
    mod = _load("repo_hygiene_audit")
    assert mod.score_repo("edithatogo/careops", 100, 0, 0) < mod.score_repo(
        "edithatogo/other", 50, 3, 2
    )
    assert mod.score_repo("edithatogo/a", 80, 2, 0) < mod.score_repo(
        "edithatogo/b", 50, 0, 0
    )


def test_model_evaluator_scoring():
    mod = _load("model_evaluator")
    assert mod.capability_tier("mistralai/mistral-large-4-1t-a52b") == 100
    assert (
        mod.score_result(
            {
                "model": "nvidia/nemotron-3-ultra-550b-a55b",
                "tool_ok": True,
                "elapsed_s": 2.0,
            }
        )
        > 0
    )
    assert (
        mod.score_result(
            {
                "model": "nvidia/nemotron-3-ultra-550b-a55b",
                "tool_ok": False,
                "elapsed_s": 1.0,
            }
        )
        < 0
    )
