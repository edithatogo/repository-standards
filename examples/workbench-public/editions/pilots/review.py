# SPDX-License-Identifier: Apache-2.0
"""Build unlabelled second-reader inputs and test the prespecified denominators."""
import csv
import io
from itertools import combinations
from pilot import read, as_csv, run, ROOT


def review():
    files = run()
    reports = read("studies")["reports"]
    record = read("outcomes")
    refs = list(csv.DictReader(io.StringIO(files["results/references.csv"])))
    cases = list(csv.DictReader(io.StringIO(files["review/maintenance.csv"])))
    strict = {r["index_pr"] for r in refs if r["day_30"]=="later_main_merge"}
    hit = {r["index_pr"] for r in refs if r["day_30"] in {"reference","later_main_merge"}}
    path = {r["index_pr"] for r in csv.DictReader(io.StringIO(files["results/path-overlap.csv"])) if int(r["shared_paths"])}
    key = []
    for c in cases:
        n = c["pr"]
        group = ("all_90" if c["days"]=="90" else "shared_path" if n in path else "later_merge_only" if n in strict
                 else "other_reference" if n in hit else "no_reference")
        key.append(dict(pr=n, days=c["days"], analyst_stratum=group))
    registry = record["registry"]
    # Retain the original empty-registry refusal without an unused binding.
    registry[-1]
    chronology = [dict(version=r["edition"],submitted=r["submitted"],endpoint=r["instrument"],day=r["day"],
                       baseline=sum(r["baseline"]) if "baseline" in r else "",
                       primary_analysed=sum(r["analysed"]) if "analysed" in r else "",
                       source=r["url"]) for r in registry]
    outcomes = [dict(pmid=p,role=role,observation=obs,locator=locator,limit=limit,
                     source=next(r["support"] if p!="28601268" else r["source"] for r in reports if r["pmid"]==p))
                for p,role,obs,locator,limit in record["observations"]]
    comparisons = [dict(report_a=a,report_b=b,reviewer="",date="",shared_study="",parent_ids="",source_a="",source_b="",
                        uncertainty="",decision="") for a,b in combinations(sorted(r["pmid"] for r in reports),2)]
    coding = [dict(pmid=r["pmid"],public_record=r["source"],reviewer="",date="",study_id="",link_basis="",day_14_scheduled="",
                   day_14_measured="",administration_mode="",result_reporting="",analysis_n="",locator="",notes="") for r in reports]
    return {"results/strata.csv":as_csv(key),"results/chronology.csv":as_csv(chronology),"results/outcomes.csv":as_csv(outcomes),
            "review/report-pairs.csv":as_csv(comparisons),"review/outcome-coding.csv":as_csv(coding)}


if __name__ == "__main__":
    import sys
    for name, val in review().items():
        path = ROOT / name
        if sys.argv[1:] == ["--build"]:
            with path.open("x") as f:
                f.write(val)
        elif sys.argv[1:] or path.read_bytes() != val.encode():
            sys.exit("Mismatch or unexpected option for " + name)
        print("OK",name)
