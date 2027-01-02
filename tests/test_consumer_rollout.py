import importlib.util
import unittest
from pathlib import Path

SPEC = importlib.util.spec_from_file_location(
    "consumer_rollout",
    Path(__file__).resolve().parent.parent / "scripts" / "consumer_rollout.py",
)
rollout = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(rollout)

PIN = "a" * 40
OLD = "b" * 40


class ConsumerRolloutTests(unittest.TestCase):
    def test_render_rewrites_standards_pin(self):
        template = f"uses: edithatogo/repository-standards/.github/workflows/x.yml@{OLD} # v1\n"
        self.assertEqual(
            rollout.render(template, PIN),
            f"uses: edithatogo/repository-standards/.github/workflows/x.yml@{PIN} # v1\n",
        )

    def test_render_leaves_other_pins_alone(self):
        template = f"uses: actions/checkout@{OLD}\n"
        self.assertEqual(rollout.render(template, PIN), template)

    def test_consumers_excludes_source_archived_and_disabled(self):
        registry = {"repositories": [
            {"name": "repository-standards", "managed_files": "detect_and_issue"},
            {"repository": "edithatogo/alpha", "managed_files": "detect_and_issue"},
            {"name": "beta", "archived": True},
            {"name": "gamma", "managed_files": "none"},
        ]}
        self.assertEqual([row["name"] for row in rollout.consumers(registry)], ["alpha"])
        self.assertEqual([row["name"] for row in rollout.consumers(registry, "alpha")], ["alpha"])
        self.assertEqual(rollout.consumers(registry, "beta"), [])

    def test_caller_files_filters_strategy_and_profile(self):
        manifest = {"files": [
            {"strategy": "managed_caller", "profiles": ["*"],
             "template": "t/a.yml", "destination": ".github/workflows/a.yml"},
            {"strategy": "materialise_if_missing_then_detect_drift", "profiles": ["*"],
             "template": "t/b.yml", "destination": "b.yml"},
            {"strategy": "managed_caller", "profiles": ["rust"],
             "template": "t/c.yml", "destination": ".github/workflows/c.yml"},
        ]}
        self.assertEqual(
            [row["destination"] for row in rollout.caller_files(manifest, "python")],
            [".github/workflows/a.yml"],
        )
        self.assertEqual(len(rollout.caller_files(manifest, "rust")), 2)

    def test_ownership_lock_labels_checked(self):
        class FakeClient:
            def __init__(self, labelled):
                self.labelled = labelled
                self.seen = []

            def call(self, method, path, payload=None):
                self.seen.append(path)
                return 200, [{"number": 1}] if self.labelled in path else []

        self.assertEqual(
            rollout.ownership_locked(FakeClient("ownership-lock"), "alpha"),
            "standards:ownership-lock",
        )
        self.assertIsNone(rollout.ownership_locked(FakeClient("unrelated"), "alpha"))


if __name__ == "__main__":
    unittest.main()
