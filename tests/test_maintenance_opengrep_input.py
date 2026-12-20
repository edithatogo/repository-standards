"""Optional caller input delegates exact dispositions to the existing SAST gate."""
import copy
import json
import unittest
from unittest.mock import patch

import yaml

import maintenance_profile as mp


class OpenGrepProfileInputTests(unittest.TestCase):
    pin = "b" * 40
    consumers = {"edithatogo/digitalequity": "tools", "edithatogo/align": "scripts"}

    def render(self, repo, *, selected=False, path=None):
        policy = copy.deepcopy(mp.PROFILE["consumers"][repo])
        policy.pop("reviewed_opengrep_findings", None)
        policy.pop("opengrep_reviewed_findings", None)
        if selected:
            policy["opengrep_reviewed_findings"] = path
        with patch.dict(mp.PROFILE["consumers"], {repo: policy}):
            return mp.render(repo, self.pin)

    def test_omission_retains_only_the_existing_source_input(self):
        for repo, source in self.consumers.items():
            with self.subTest(repo=repo):
                files = self.render(repo)
                workflow = yaml.load(files[mp.WORKFLOW], Loader=yaml.BaseLoader)
                self.assertEqual(workflow["jobs"]["opengrep"]["with"], {"source_path": source})
                self.assertNotIn(b"reviewed_findings", files[mp.EVENTS])

    def test_selection_adds_only_one_literal_input_and_preserves_other_bytes(self):
        for repo, source in self.consumers.items():
            baseline = self.render(repo)
            for path in (".github/opengrep-reviewed-findings.json", "reviews/scan_v1.json"):
                with self.subTest(repo=repo, path=path):
                    actual = self.render(repo, selected=True, path=path)
                    existing_line = f"      source_path: {source}\n".encode()
                    selected_line = ("      reviewed_findings: " + json.dumps(path) + "\n").encode()
                    self.assertEqual(baseline[mp.WORKFLOW].count(existing_line), 1)
                    self.assertEqual(
                        actual[mp.WORKFLOW],
                        baseline[mp.WORKFLOW].replace(existing_line, existing_line + selected_line),
                    )
                    self.assertEqual(actual[mp.EVENTS], baseline[mp.EVENTS])
                    workflow = yaml.load(actual[mp.WORKFLOW], Loader=yaml.BaseLoader)
                    job = workflow["jobs"]["opengrep"]
                    self.assertEqual(job["with"], {"source_path": source, "reviewed_findings": path})
                    self.assertEqual(
                        job["uses"],
                        f"{mp.PRODUCER}/.github/workflows/reusable-opengrep-sast.yml@{self.pin}",
                    )

    def test_selection_cannot_be_empty_nonstring_or_ambiguous_path_data(self):
        invalid = (
            None, False, 0, [], {}, "", " ", "/review.json", "../review.json",
            "reviews/../review.json", "./review.json", "reviews//review.json",
            "reviews/./review.json", "reviews/review.json/", "C:/review.json",
            "reviews\\review.json", "reviews/*.json", "review.json\n",
            "review.json\r", "reviews/review;echo.json", "review'.json",
            "${{ secrets.VALUE }}", "review.yaml", "review.JSON",
            "reviews/__TARGETS__.json", "__PIN__.json", "reviews/__OPENGREP__.json",
            "reviews/__UNKNOWN__.json",
        )
        for path in invalid:
            with self.subTest(path=path), self.assertRaises(ValueError):
                self.render("edithatogo/align", selected=True, path=path)

    def test_existing_path_byte_bound_is_enforced(self):
        accepted = "r" * 155 + ".json"
        workflow = yaml.load(
            self.render("edithatogo/align", selected=True, path=accepted)[mp.WORKFLOW],
            Loader=yaml.BaseLoader,
        )
        self.assertEqual(workflow["jobs"]["opengrep"]["with"]["reviewed_findings"], accepted)
        with self.assertRaisesRegex(ValueError, "relative profile path"):
            self.render("edithatogo/align", selected=True, path="r" + accepted)

    def test_boolean_and_path_selectors_cannot_be_combined(self):
        for repo in self.consumers:
            for selected in (False, True):
                for path in (".github/opengrep-reviewed-findings.json", "reviews/scan_v1.json"):
                    policy = copy.deepcopy(mp.PROFILE["consumers"][repo])
                    policy["reviewed_opengrep_findings"] = selected
                    policy["opengrep_reviewed_findings"] = path
                    with (self.subTest(repo=repo, selected=selected, path=path),
                          patch.dict(mp.PROFILE["consumers"], {repo: policy}),
                          self.assertRaisesRegex(ValueError, "ambiguous OpenGrep")):
                        mp.render(repo, self.pin)

    def test_consumer_selection_does_not_change_another_consumers_default(self):
        other = mp.render("edithatogo/digitalequity", self.pin)
        self.render("edithatogo/align", selected=True, path=".github/opengrep-reviewed-findings.json")
        self.assertEqual(mp.render("edithatogo/digitalequity", self.pin), other)


if __name__ == "__main__":
    unittest.main()
