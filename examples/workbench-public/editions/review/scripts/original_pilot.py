# SPDX-License-Identifier: Apache-2.0
"""Recompute the two descriptive pilots from minimised, frozen public data."""
from datetime import datetime, timedelta
from pathlib import Path
import csv
import io
import json
import re
import sys

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "inputs"


def read(name):
    return json.loads((DATA / (name + ".json")).read_text())


def stamp(s):
    if not re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", s):
        raise ValueError("Expected a UTC timestamp")
    return datetime.fromisoformat(s)


def as_csv(records, columns=None):
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=columns or list(records[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(records)
    return buffer.getvalue()


def classify(row, stop):
    n, main, created, closed, merged, sha, title = row
    if not main or stamp(created) > stop:
        return None
    if merged and (stamp(merged) < stamp(created) or not re.fullmatch("[a-f0-9]{40}", sha or "")):
        raise ValueError("Invalid merge")
    if closed and stamp(closed) < stamp(created):
        raise ValueError("Invalid closure")
    if merged and stamp(merged) <= stop:
        return "merged"
    return "closed_unmerged" if closed and stamp(closed) <= stop else "open"


def window(merged, stop, days):
    if merged is None:
        return "", "ineligible"
    end = stamp(merged) + timedelta(days=days)
    return end.strftime("%Y-%m-%dT%H:%M:%SZ"), "elapsed" if end <= stop else "censored"


def groups(reports):
    # Connected components of a bipartite report-to-parent graph.
    ids = {r["pmid"] for r in reports}
    if len(ids) != len(reports):
        raise ValueError("Repeated publication")
    members = {}
    for report in reports:
        if report["parents"]:
            part = {report["pmid"]}
            for parent in report["parents"]:
                part.update(members.get(parent, set()))
            for key, previous in list(members.items()):
                if part & previous:
                    members[key] = part
            for parent in report["parents"]:
                members[parent] = part
    return {pmid: "group-" + min(group) for group in members.values() for pmid in group}


def check_split(group, assignment):
    by_group = {}
    for pmid, split in assignment.items():
        if pmid not in group:
            raise ValueError("Unresolved source")
        if by_group.setdefault(group[pmid], split) != split:
            raise ValueError("Shared source across partitions")


def components(pairs, require_overlap):
    # Include the same nodes in both sensitivity analyses. An isolated node
    # means only that no qualifying edge was found in this sample.
    nodes = sorted({k for pair in pairs for k in pair})
    graph = {k:{k} for k in nodes}
    for (a,b), record in pairs.items():
        if require_overlap and not record["shared_paths"]:
            continue
        joined = graph[a] | graph[b]
        for k in joined:
            graph[k] = joined
    return {k:min(graph[k]) for k in nodes}


def screen(rows, stop):
    flags = []
    for n, row in rows.items():
        if not row[6] or classify(row, stop) != "merged":
            continue
        for ref in re.findall(r"#(\d+)\b", row[6]):
            original = rows.get(int(ref))
            if original and classify(original, stop) == "merged" and original[4] < row[4]:
                flags.append([int(ref), n])
    return flags


def run():
    spec, events, studies = read("protocol"), read("references"), read("studies")
    stop, windows = stamp(spec["checkpoint"]), spec["timepoints_days"]
    summary = {"checkpoint": spec["checkpoint"], "unit": "one pull request targeting main",
               "repositories": {}, "event_review": {}, "outcome_status": "unknown"}
    episodes, audit = [], []
    for repo in spec["repositories"]:
        rows = read(repo)
        indexed = {row[0]: row for row in rows}
        if len(indexed) != len(rows):
            raise ValueError("Duplicate PR")
        if repo == "repository-standards":
            sources = indexed
        start = len(episodes)
        for row in rows:
            n, main, created, closed, merged, sha, title = row
            state = classify(row, stop)
            if state is None:
                continue
            merged = merged if state == "merged" else None
            episode = dict(repository=repo, pr=n, state=state, opened=created, merged=merged,
                           merged_after_hours=round((stamp(merged)-stamp(created)).total_seconds()/3600, 3) if merged else None,
                           link=f"https://github.com/edithatogo/{repo}/pull/{n}")
            for days in windows:
                episode[f"due_{days}"], episode[f"window_{days}"] = window(merged, stop, days)
            episode["outcome"] = "unknown" if merged else "ineligible"
            episodes.append(episode)
        cohort = episodes[start:]
        m = {s:sum(t["state"] == s for t in cohort) for s in ("merged", "open", "closed_unmerged")}
        m.update(retrieved=len(rows), main=len(cohort), excluded=len(rows)-len(cohort),
                 keyword_titles=sum(bool(row[6]) for row in rows), reversal_title_links=screen(indexed, stop))
        for days in windows:
            m[f"elapsed_{days}"] = sum(t[f"window_{days}"]=="elapsed" for t in cohort)
            m[f"censored_{days}"] = m["merged"] - m[f"elapsed_{days}"]
            m[f"next_{days}"] = min((t[f"due_{days}"] for t in cohort if t[f"window_{days}"]=="censored"),default=None)
        summary["repositories"][repo] = m
    eligible = {t["pr"]:t for t in episodes if t["window_30"] == "elapsed" and t["repository"]=="repository-standards"}
    if set(eligible) != set(map(int, events)):
        raise ValueError("Timeline coverage mismatch")
    for pr, item in eligible.items():
        for other, when in events[str(pr)]:
            if stamp(when) > stop:
                continue
            src = sources[other]
            audit.append(dict(index_pr=pr, referencing_pr=other, reference_utc=when,
                              main=src[1], opened=src[2], merged=src[4] if src[4] and stamp(src[4])<=stop else "",
                              elapsed_days=round((stamp(when)-stamp(item["merged"])).total_seconds()/86400,3)))
    for days in windows:
        sample = {n:t for n,t in eligible.items() if t[f"window_{days}"]=="elapsed"}
        for event in audit:
            n, when = event["index_pr"], event["reference_utc"]
            if n not in sample:
                event[f"day_{days}"] = "censored"
                continue
            begin, end = sample[n]["merged"], sample[n][f"due_{days}"]
            label = "outside"
            if begin < when <= end:
                label = "reference"
                if event["main"] and begin < event["opened"] <= event["merged"] <= end:
                    label = "later_main_merge"
            event[f"day_{days}"] = label
        inside = [a for a in audit if a[f"day_{days}"] in {"reference","later_main_merge"}]
        later = [a for a in inside if a[f"day_{days}"] == "later_main_merge"]
        summary["event_review"][days] = dict(eligible=len(sample),events_observed=sum(a["index_pr"] in sample for a in audit),
            in_window_references=len(inside),index_prs_referenced=len({a["index_pr"] for a in inside}),
            index_prs_with_later_main_merge=len({a["index_pr"] for a in later}),
            distinct_later_main_prs=len({a["referencing_pr"] for a in later}),repairs=None)
    # Supplement 3. Shared path identifiers permit equality tests without listing file names.
    paths = read("shared-paths")
    pairs = {}
    for e in audit:
        if e["day_30"] == "later_main_merge":
            a, b = e["index_pr"], e["referencing_pr"]
            overlap = len(set(paths[str(a)]["path_ids"]) & set(paths[str(b)]["path_ids"]))
            pairs[a,b] = dict(index_pr=a, later_pr=b, shared_paths=overlap,
                              index_link=eligible[a]["link"], later_link=f"https://github.com/edithatogo/repository-standards/pull/{b}",
                              disposition="needs_review")
    summary["event_review"]["shared_paths"] = dict(
        distinct_pairs=len(pairs), pairs_sharing_paths=sum(p["shared_paths"]>0 for p in pairs.values()),
        index_prs_with_shared_path=len({a for (a,b),p in pairs.items() if p["shared_paths"]}),
        repairs=None)
    clusters = components(pairs, False)
    restricted = components(pairs, True)
    cluster_rows = [dict(pr=n, all_linked_group=clusters[n],shared_path_group=restricted[n],
                    status="exploratory_only") for n in clusters]
    summary["event_review"]["group_sensitivity"] = {}
    for key, partition in (("all_pairs",clusters), ("shared_paths_only",restricted)):
        sizes = [list(partition.values()).count(g) for g in set(partition.values())]
        summary["event_review"]["group_sensitivity"][key] = dict(
             nodes=len(partition),groups=len(sizes),largest=max(sizes),singletons=sizes.count(1))
    reports = studies["reports"]
    mapping = groups(reports)
    parents = {p["id"] for p in studies["registries"]}
    for r in reports:
        if not set(r["parents"]) <= parents:
            raise ValueError("Unrecognised study")
    check_split(mapping,{pmid:"development" for pmid in mapping})
    links = [dict(pmid=r["pmid"], role=r["kind"], cohort=parent, status="source_supported" if parent else "held",
                  possible_parent=r.get("candidate",""), validation_group=mapping.get(r["pmid"],"unassigned"),
                  disposition="development_only" if parent else "quarantine", locator=r["support"], evidence=r["basis"])
             for r in reports for parent in r["parents"] or [""]]
    summary["study_linkage"] = dict(reports=len(reports),linked_reports=len(mapping),unresolved=len(reports)-len(mapping),
        confirmed_edges=sum(len(r["parents"]) for r in reports),parent_studies=len({p for r in reports for p in r["parents"]}),
        components=len(set(mapping.values())),independent_holdouts=0,clinical_use=False)
    # Enumerate all nonempty labelled partitions of these five development reports.
    labels = sorted(mapping)
    if len(labels) > 15:
        raise ValueError("Split stress test limited to small pilot sets")
    tests = []
    for mask in range(1, 2**len(labels)-1):
        assignment = {label:("test" if mask & (1 << i) else "train") for i,label in enumerate(labels)}
        def side(tag):
            return " ".join(p for p in labels if assignment[p] == tag)
        try:
            check_split(mapping, assignment)
        except ValueError:
            decision = "reject"
        else:
            decision = "separate"
        tests.append(dict(train_pmids=side("train"), test_pmids=side("test"),decision=decision))
    summary["study_linkage"].update(partitions_checked=len(tests),
        partitions_rejected=sum(x["decision"]=="reject" for x in tests),
        remove_one_report_components={r["pmid"]:len(set(groups([x for x in reports if x!=r]).values())) for r in reports})
    queue = [dict(repository="repository-standards",pr=n,link=t["link"],days=days,window_end=t[f"due_{days}"],
             reviewer="",relation="",evidence_url="",outcome="",attribution="",effort_minutes="",cost="",currency="")
             for n,t in eligible.items() for days in windows if t[f"window_{days}"]=="elapsed"]
    return {"results/groups.csv":as_csv(cluster_rows),
            "results/summary.json":json.dumps(summary,indent=2)+"\n", "results/follow-up.csv":as_csv(episodes),
            "results/references.csv":as_csv(audit), "results/study-links.csv":as_csv(links),
            "results/path-overlap.csv":as_csv(list(pairs.values())),
            "results/split-check.csv":as_csv(tests), "review/maintenance.csv":as_csv(queue)}


if __name__ == "__main__":
    for name, content in run().items():
        path = ROOT / name
        if sys.argv[1:] == ["--build"]:
            with path.open("x") as file:
                file.write(content)
        elif sys.argv[1:] or path.read_bytes() != content.encode():
            sys.exit("Mismatch or unexpected option for " + name)
        print("OK", name)
