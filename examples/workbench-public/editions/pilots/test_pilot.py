# SPDX-License-Identifier: Apache-2.0
import csv
import io
import json
import unittest
from collections import Counter
from itertools import permutations
from pilot import classify, window, screen, read, run, groups, check_split, stamp
from review import review

base = [1,True,"2026-01-01T10:00:00Z",None,None,None,None]
stop = stamp("2026-02-01T10:00:00Z")


class PilotTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = {**run(), **review()}
        cls.stats = json.loads(cls.files["results/summary.json"])
        cls.pubs = read("studies")["reports"]

    def rows(self,name):
        return list(csv.DictReader(io.StringIO(self.files[name+".csv"])))

    def test_time_boundary(self):
        for days, date in ((30, "2026-01-02"),(90, "2025-11-03")):
            self.assertEqual(window(date+"T10:00:00Z",stop,days)[1],"elapsed")
            self.assertEqual(window(date+"T10:00:01Z",stop,days)[1],"censored")
        self.assertEqual(window(None,stop,30)[1],"ineligible")

    def test_later_merge_does_not_leak(self):
        self.assertEqual(classify(base,stop),"open")
        later = base[:3]+["2026-02-02T01:00:00Z"]*2+["1"*40,None]
        self.assertEqual(classify(later,stop),"open")
        self.assertIsNone(classify([1,False,*base[2:]],stop))
        self.assertIsNone(classify([1,True,later[3],None,None,None,None],stop))
        self.assertEqual(classify(base[:3]+[base[2],None,None,None],stop),"closed_unmerged")

    def test_explicit_title_link(self):
        a=base[:3]+[base[2],base[2],"a"*40,None]
        b=[2,*base[1:3],"2026-01-03T00:00:00Z","2026-01-03T00:00:00Z","b"*40,"Revert #1"]
        self.assertEqual(screen({1:a,2:b},stop),[[1,2]])
        b[6]="rollback rehearsal"
        self.assertFalse(screen({1:a,2:b},stop))

    def test_cohort(self):
        a,b=self.stats["repositories"].values()
        self.assertEqual([a["retrieved"]+b["retrieved"],a["excluded"]+b["excluded"]],[827,28])
        self.assertEqual([a["merged"],a["elapsed_30"],a["elapsed_90"]],[416,53,13])
        self.assertEqual([b["merged"],b["elapsed_30"],b["elapsed_90"]],[340,0,0])
        for cohort in (a,b):
            self.assertEqual(cohort["open"]+cohort["closed_unmerged"]+cohort["merged"],cohort["main"])
            for d in ("30","90"):
                self.assertEqual(cohort["elapsed_"+d]+cohort["censored_"+d],cohort["merged"])
        self.assertEqual(Counter(r["outcome"] for r in self.rows("results/follow-up")),{"unknown":756,"ineligible":43})

    def test_followup_joins(self):
        rows=self.rows("results/path-overlap")
        self.assertEqual((len(rows),sum(int(row["shared_paths"])>0 for row in rows)),(34,9))
        # The subsequent PR need not have its own mature horizon.
        self.assertIn("137",{r["later_pr"] for r in rows})
        self.assertNotIn("137",{r["pr"] for r in self.rows("review/maintenance")})
        self.assertEqual(Counter(r["analyst_stratum"] for r in self.rows("results/strata")),
                         {"no_reference":25,"other_reference":4,"later_merge_only":17,"shared_path":7,"all_90":13})
        self.assertIsNone(self.stats["event_review"]["90"]["repairs"])

    def test_union_independent_of_order(self):
        expected=groups(self.pubs)
        for order in permutations(self.pubs):
            self.assertEqual(groups(order),expected)
        self.assertEqual(len(set(expected.values())),1)

    def test_hold_or_conflict(self):
        with self.assertRaises(ValueError):
            check_split(groups(self.pubs),{"28601268":"train","25975429":"test"})
        with self.assertRaises(ValueError):
            check_split({},{"unknown":"train"})
        with self.assertRaises(ValueError):
            groups(self.pubs*2)

    def test_remove_bridge(self):
        reduced=groups([r for r in self.pubs if r["pmid"]!="30835744"])
        self.assertEqual(len(set(reduced.values())),2)
        check_split(reduced,{"28601268":"train","25975429":"test"})

    def test_independent_direct_overlap(self):
        # An independent set-intersection calculation without component labels.
        ids={r["pmid"]:set(r["parents"]) for r in self.pubs}
        counts=Counter()
        for row in self.rows("results/split-check"):
            def parents(k): return set().union(*(ids[x] for x in row[k].split()))
            overlap=parents("train_pmids") & parents("test_pmids")
            self.assertTrue(overlap)
            counts[tuple(sorted(overlap))]+=1
        self.assertEqual(counts,{("NCT01651299",):2,("NCT01864200",):14,("NCT01651299","NCT01864200"):14})

    def test_registry_time_and_denominators(self):
        r=read("outcomes")
        initial, last=r["registry"]
        self.assertLess(initial["first_posted"][:7],initial["study_start_month"])
        self.assertEqual((initial["instrument"],initial["day"]),(last["instrument"],last["day"]))
        self.assertEqual((sum(last["baseline"]),sum(last["analysed"]),r["secondary_sample"]["n"]),(74,73,72))

    def test_unlabelled_review(self):
        for name,n in [("report-pairs",10),("maintenance",66),("outcome-coding",5)]:
            rows=self.rows("review/"+name)
            self.assertEqual(len(rows),n)
            self.assertTrue(all(not r["reviewer"] and not r.get("outcome") and not r.get("decision") for r in rows))


if __name__ == "__main__":
    unittest.main()
