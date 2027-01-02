"""Tests for the scheduled registry-settings apply gate."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scheduled_apply import decide_action, registry_names


def test_apply_requires_app_token_complete_inspection_and_drift():
    assert decide_action(True, True, 1) == "apply"
    assert decide_action(False, True, 1) == "plan-or-inspect"
    assert decide_action(True, False, 1) == "inspect"
    assert decide_action(True, True, 0) == "plan"


def test_registry_names_only_owner_repositories():
    registry = {
        "repositories": [
            {"repository": "edithatogo/repository-standards"},
            {"repository": "other/ignored"},
            {"repository": "edithatogo/bad name"},
        ]
    }
    assert registry_names(registry, "edithatogo") == ["repository-standards"]
