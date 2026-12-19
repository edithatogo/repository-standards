"""Reviewed npm inputs require coherent dependency and image qualification."""

import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
REVIEWED_PATH = "security/offline-ai/provision/promptfoo/**"


class ReviewedNpmRenovateTests(unittest.TestCase):
    def test_reviewed_npm_inputs_retain_explicit_automerge_hold(self):
        config = json.loads((ROOT / "renovate.json").read_text())
        self.assertIn("github>edithatogo/renovate-config", config["extends"])
        rules = config.get("packageRules", [])
        matches = [r for r in rules if r.get("matchFileNames") == [REVIEWED_PATH]]
        self.assertEqual(len(matches), 1)
        rule = matches[0]
        self.assertIs(rule.get("automerge"), False)
        self.assertIs(rule.get("platformAutomerge"), False)
        self.assertTrue(rule.get("enabled", True))
        self.assertNotIn("matchUpdateTypes", rule)


if __name__ == "__main__":
    unittest.main()
