"""Aggregate complete measured windows. Input from the independent, pinned commission only."""
import re
import sys

import maintenance_capabilities as mc
from maintenance_completion import positive, require, sha


def rows(window, field):
    items = window[field]
    require(type(items) is list and len({i["id"] for i in items if positive(i["id"])}) == len(items),
            "ambiguous_observations")
    return items


def count(value):
    require(type(value) is int and 0 <= value < 2**31, "unmeasured_count")
    return value


def summarize(window):
    modules = window["modules"]
    require(window["complete"] is True and sha(window["producer"]) and type(modules) is list
            and 0 < len(modules) == len(set(modules)) and set(modules) <= mc.CATALOG["modules"].keys(),
            "incomplete_window")
    targets = rows(window, "targets")
    ids = {r["id"] for r in targets}
    keys = ("eligible", "adopted", "held")
    require(ids and all(type(t[k]) is bool for k in keys for t in targets), "missing_observation")
    jobs, prs = rows(window, "jobs"), rows(window, "prs")
    require(all(j["conclusion"] in {"success", "skipped", "failure", "cancelled", "timed_out", "action_required"}
                for j in jobs), "unknown_job")
    seconds = sum(count(j["seconds"]) for j in jobs)
    changes, accepted, reverted = set(), set(), set()
    for pr in prs:
        require(positive(pr["target"]) and pr["target"] in ids and re.fullmatch("[a-f0-9]{64}", pr["change"])
                and type(pr["accepted"]) is bool and type(pr["reverted"]) is bool, "unmeasured_change")
        change = (pr["target"], pr["change"])
        changes.add(change)
        if pr["accepted"]:
            accepted.add(change)
        if pr["reverted"]:
            reverted.add(change)
    n = len(accepted - reverted)
    return {**{k: sum(t[k] for t in targets) for k in keys}, "drift": sum(count(t["drift"]) for t in targets),
            "prs": len(prs), "duplicate_prs": len(prs) - len(changes), "accepted_changes": n,
            "failed_checks": sum(j["conclusion"] not in {"success", "skipped"} for j in jobs),
            "reversions": sum(p["reverted"] for p in prs), "incorrect_closures": count(window["incorrect_closures"]),
            "runner_seconds": seconds, "runner_minutes": seconds / 60,
            "minutes_per_accepted_change": seconds / (60*n) if n else None,
            "prs_per_accepted_change": len(prs) / n if n else None}


def compare(baseline, candidate):
    before, after = summarize(baseline), summarize(candidate)
    require(baseline["producer"] != candidate["producer"] and baseline["modules"] == candidate["modules"]
            and {r["id"] for r in baseline["targets"]} == {r["id"] for r in candidate["targets"]}
            and all(not {r["id"] for r in baseline[k]}.intersection(r["id"] for r in candidate[k])
                    for k in ("jobs", "prs")), "incomparable_samples")
    # More work can lower unit costs while consuming more of the runner budget.
    # A gain on one pilot must not offset a lost adoption or a new hold on another.
    previous = {t["id"]: t for t in baseline["targets"]}
    costs = ("held", "drift", "failed_checks", "duplicate_prs", "reversions", "runner_seconds",
             "incorrect_closures", "minutes_per_accepted_change", "prs_per_accepted_change")
    improved = (all(s["accepted_changes"] and s["runner_seconds"] > 0 for s in (before, after))
                and all(any(j["conclusion"] == "success" for j in w["jobs"]) for w in (baseline, candidate))
                and all(t["eligible"] >= previous[t["id"]]["eligible"]
                        and t["adopted"] >= previous[t["id"]]["adopted"]
                        and t["held"] <= previous[t["id"]]["held"] and t["drift"] <= previous[t["id"]]["drift"]
                        for t in candidate["targets"])
                and not after["incorrect_closures"] and not after["reversions"]
                and after["accepted_changes"] >= before["accepted_changes"]
                and all(after[k] <= before[k] for k in costs) and any(after[k] < before[k] for k in costs))
    return {"baseline": before, "candidate": after, "measured_improvement": improved, "write_authorized": False}


def promotion(config, record):
    """Reviewed pin history is append-only. A rollback reuses an already reviewed entry."""
    revisions = config["revisions"]
    current, = (r for r in revisions if r["commit"] == config["producer"])
    if current == revisions[0]:
        return None  # Initial pilot establishes the baseline.
    sample, review = record["promotion"]["sample"], record["promotion"]["review"]
    candidate = sample["candidate"]
    previous = revisions[revisions.index(current)-1]
    changed = {m for m in current["pins"].keys() | previous["pins"].keys()
               if previous["pins"].get(m, previous["commit"]) != current["pins"].get(m, current["commit"])}
    result = compare(**sample)
    require(result["measured_improvement"] and sample["baseline"]["producer"] == previous["commit"]
            and candidate["producer"] == current["commit"] and changed <= set(candidate["modules"])
            and {t["id"] for t in candidate["targets"]} == set(record["pilots"])
            and review["sample_sha256"] == mc.digest(sample) and review["conclusion"] == "approved"
            and all(positive(review[k]) for k in ("reviewer_id", "author_id"))
            and review["reviewer_id"] != review["author_id"] and re.fullmatch("[a-f0-9]{64}", review["regression_sha256"]),
            "promotion_unverified")
    return result


if __name__ == "__main__":
    try:
        sample = mc.strict_json_loads(sys.stdin.buffer.read(65537), max_bytes=65536)
        print(mc.canonical(compare(**sample)).decode())
    except (ValueError, TypeError, KeyError, AttributeError, RecursionError):
        sys.exit("Incomplete or incomparable measurements.")
