# SPDX-License-Identifier: Apache-2.0
"""Rebuild public evidence tables from retained metadata and curated readings."""
from pathlib import Path
from datetime import datetime, timedelta
import csv
import io
import json

BASE = Path(__file__).resolve().parent


def load(name):
    return json.loads((BASE / "inputs" / (name + ".json")).read_text())


def table(fields, rows):
    out = io.StringIO(newline="")
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(fields.split())
    writer.writerows(rows)
    return out.getvalue()


def check(ok, message):
    if not ok:
        raise ValueError(message)


def run():
    records, windows = load("pairs"), load("windows")
    labels = {r[0]: r[1:] for r in load("readings")}
    limits = load("parameters")["horizons_days"]
    pairs, commits, assignment, used = [], [], {}, set()
    meanings = dict(R="Functional correction", A="Adaptation or integration",
                    O="Editorial or incidental", U="Unresolved")
    for p in records:
        n, repo, start, later = p["id"], p["repo"], p["original"], p["follow"]
        label, detail, reason, locator = labels[n]
        sha = later["merge_commit_sha"]
        check(p["commit"].endswith("/"+sha), "Missing full merge link")
        rows = [i for i, w in enumerate(windows) if w["repo"] == repo
                and int(w["index"]) == start["number"] and w["commit"] == sha]
        check(rows and not used.intersection(rows), "Unmapped or reused row")
        used.update(rows)
        days = sorted(int(windows[i]["days"]) for i in rows)
        check(len(set(days)) == len(days), "Duplicate horizon")
        original = datetime.fromisoformat(start["merged_at"])
        for i in rows:
            w = windows[i]
            when = datetime.fromisoformat(w["utc"])
            check(when.timestamp() == int(p["utc"]), "Git event time")
            check(0 < (when-original).total_seconds() <= int(w["days"])*86400, "Window")
            check(int(w["introduced_lines_removed_or_replaced"]) == sum(p["line_counts"]), "Lines")
            check(w["source"] == p["commit"], "Commit mismatch")
        check(days == [d for d in limits if d in p["eligible"] and when <= original+timedelta(days=d)], "Nested windows")
        pairs.append([n, repo, start["number"], later["number"], label, meanings[label],
                      detail, reason, "unknown", " / ".join(map(str,days)), sum(p["line_counts"]),
                      locator, start["html_url"], later["html_url"], p["commit"],
                      load("stable")["html_url"] if n=="14" else ""])
        assignment.setdefault(sha, []).append((p, label))
    check(len(used) == len(windows) and len(labels)==len(pairs), "Incomplete trace")
    for sha, items in assignment.items():
        p = items[0][0]
        codes = [code for _,code in items]
        commits.append([p["repo"],p["follow"]["number"],
                        " / ".join(str(x["original"]["number"])+" "+c for x,c in items),
                        "mixed including correction" if "R" in codes else
                        "adaptation or integration" if "A" in codes else "editorial or incidental",
                        "unknown", p["commit"], p["follow"]["html_url"]])
    trials = [[r["study"],r["start"],r["end"],r["enrolment"]["count"],
               r["enrolment"]["type"]," / ".join(r["duke"]),r["lists_33790901"],r["url"]]
              for r in load("trials")]
    return {
        "pairs.csv":table("pair repository original_pr later_pr code classification scope evidence causal_attribution windows_days changed_lines locator original_url later_url commit_url additional_url", pairs),
        "commits.csv":table("repository later_pr original_pr_and_code observed_scope causal_attribution commit_url later_url", commits),
        "clinical.csv":table("dimension disposition evidence locator source",load("clinical")),
        "registries.csv":table("study start completion registered_n enrolment_type listed_duke_site lists_pmid_33790901 source",trials),
    }


if __name__ == "__main__":
    for name, content in run().items():
        (BASE/"results"/name).write_bytes(content.encode())
