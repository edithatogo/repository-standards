# Workbench public evidence review
Open [the dashboard](index.html) for the maintenance observations and clinical study comparisons. The results stay offline until you follow a public link. The two Workbench conversations received inline summaries and returned automated readings. The portable packet is local.

## Replay
Use CPython 3.15.1. The first two commands work offline with the runtime available. The last two add Repository Standards F04 validation. Installing the optional dependency may require network access.

```sh
uv venv --python 3.15.1 .venv
.venv/bin/python -B verify.py
uv pip install --python .venv/bin/python fastjsonschema==2.22.3
.venv/bin/python -B verify.py --f04
```

Read inputs/protocol.json for selection, chronology and limits. The run is retrospective. Each input is a frozen public-data extract or a recorded judgement. SHA256SUMS covers every original file except itself. Replay reconstructs the CSVs from retained inputs. It does not contact GitHub or re-read the papers.

## Maintenance evidence
The public Git histories were read from isolated bare snapshots with Git 2.56.1. No repository working tree was changed. Each repository JSON contains a pinned revision, complete reachable commit IDs, and an extract of first-parent history near the selected windows. Each history row holds a commit ID, UTC epoch seconds, local integer path IDs, and changed hunk coordinates for tracked paths. The four hunk fields are old start, old count, new start and new count. Path IDs have meaning only within one repository. No source text is included.

Each index row holds PR number, days, merge timestamp and SHA. The check rows record PR, days, newly introduced lines at merge and surviving original lines at window end from Git blame with first-parent traversal. Each timeline event records a same-repository referencing PR number and timestamp. PR references can come from other changes than the ones observed editing lines. Repository histories showed no shared commits, which does not exclude common contributors, copied code or overlapping dependencies.

The review includes the original 25 unreferenced controls. Day 90 observations overlap day 30. The 95 index, follow-up and window combinations in line-edits.csv map to 54 distinct commits in commit-review.csv. Broad subject and file categories are provisional screening decisions. Detailed source review covers selected links in maintenance-pairs.csv. No outcome is assigned merely because no later edit was detected. First-parent comparisons can miss activity outside the branch or in other files. File moves, repeated lines and formatting may inflate the count. Only the original 53 plus the two external tens were selected. The separate prospective intake screen found no new eligible PRs by its own cutoff.

## Clinical reporting
Study sources and locators are in results/studies.csv. The two readers were automated and reviewed the same analyst-selected public summaries. Comparison of short descriptions and detailed source evidence is exploratory. Missing dates justify a hold under the selected rule without implying that two studies share participants. The curated group test checks partition logic only. No subject-level data were used.

## Next reading
Give each independent reader a separate copy of the review folder with public source access. Keep all analyst results separate until the readings are locked. Preserve disagreements, source locations and dates. A further reader can adjudicate discrepancies. Keep intervention attribution, cost, effect and missing evidence unknown. No operational changes, release, new data collection schedule, scientific acceptance or clinical use is implied.
