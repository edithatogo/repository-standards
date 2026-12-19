# SPDX-License-Identifier: Apache-2.0
import csv
import io
import unittest
from collections import Counter
from unittest.mock import patch
import replay


class Checkpoint(unittest.TestCase):
    def setUp(self):
        output = replay.run()
        self.pairs = list(csv.DictReader(io.StringIO(output["pairs.csv"])))
        self.commits = list(csv.DictReader(io.StringIO(output["commits.csv"])))

    def test_distinct(self):
        self.assertEqual(len(self.pairs), 16)
        self.assertEqual(len({p["original_url"] for p in self.pairs}), 12)
        self.assertEqual(len({p["commit_url"] for p in self.pairs}), 11)
        self.assertEqual(len(self.commits), 11)
        self.assertEqual(len({p["original_url"] for p in self.pairs}|{p["later_url"] for p in self.pairs}),20)

    def test_horizons(self):
        self.assertEqual(Counter(w["days"] for w in replay.load("windows")),{"30":14,"90":4})
        self.assertEqual([p["pair"] for p in self.pairs if "/" in p["windows_days"]],["13","15"])
        self.assertEqual(self.pairs[13]["windows_days"],"90")

    def test_counts_and_causation(self):
        self.assertEqual(Counter(p["code"] for p in self.pairs),{"A":11,"O":4,"R":1})
        self.assertEqual([(p["original_pr"],p["later_pr"]) for p in self.pairs if p["code"]=="R"],[("122","150")])
        self.assertTrue(all(p["causal_attribution"]=="unknown" for p in self.pairs+self.commits))
        self.assertEqual(Counter(c["observed_scope"] for c in self.commits),
                         {"mixed including correction":1,"adaptation or integration":6,"editorial or incidental":4})

    def test_click(self):
        self.assertEqual(replay.load("stable")["parents_containing_change"],[2])
        self.assertEqual(self.pairs[-1]["later_pr"],"2956")
        self.assertIn("565f36d",self.pairs[-1]["commit_url"])

    def test_incomplete_window_rejected(self):
        original = replay.load
        windows = [r for r in original("windows") if not (r["index"]=="2796" and r["days"]=="90")]
        with patch("replay.load",side_effect=lambda name: windows if name=="windows" else original(name)):
            with self.assertRaisesRegex(ValueError,"Nested windows"):
                replay.run()

    def test_study_record_separation(self):
        obs,trial,parent,sub = replay.load("trials")
        self.assertEqual([r["enrolment"]["count"] for r in [obs,trial,sub]],[20,74,15])
        self.assertTrue(all(x["end"] < sub["start"] and x["duke"] for x in [obs,trial]))
        self.assertTrue(parent["lists_33790901"])
        self.assertFalse(sub["lists_33790901"])
        self.assertEqual(sub["enrolment"]["type"],"ACTUAL")
        self.assertIn(["Endpoint","Ineligible"],[r[:2] for r in replay.load("clinical")])
        self.assertIn(["Time origin","Unresolved"],[r[:2] for r in replay.load("clinical")])

    def test_supplementary_search(self):
        p = replay.load("pubmed")
        self.assertEqual(len(p["reports"]),6)
        self.assertEqual(set(p["matches"])-{r["pmid"] for r in p["reports"]},{"34574532","30175628"})
        self.assertEqual(len(p["common_name"]),1)
        self.assertEqual({r["pmid"] for r in p["reports"] if r["common_name_positions"]==[1]},
                         {"33790901","28601268","30835744"})


if __name__=="__main__":
    unittest.main(verbosity=2)
