# Public evidence review
Open [the local review](index.html). Expand any later commit to see its original pull requests. Source links go to public sites. The local tables work offline.

## What was counted
In results/commits.csv, each of 11 later commits appears once. In results/pairs.csv each relationship to an earlier pull request appears once. The 16 pairs come from 12 earlier pull requests. The 18 observations in inputs/windows.json include two pairs measured at both 30 and 90 days. Each eligible time window is taken from the previous sample. The 90-day window was unavailable for these Repository Standards originals at the cutoff.

R means a supported correction to an existing feature. A covers adaptation, expansion and integration. O covers editorial or incidental overlap. U means unresolved. Each code concerns one specific relationship. For example, #150 contains both R and A. A change class does not establish who caused a failure. All 16 causal attributions remain unknown. The seven tests check the data transformations and saved decisions. They cannot validate the scientific judgements.

## US study
The clinical record separates what the article reports from what the candidate registration reports. NCT02182180 is the broad parent. The exact link to NCT03170297 remains unresolved. Keep PMID 33790901 outside the locked comparison. Reconsider the endpoint if a public record reconciles enrolment, shows the timing from the bite and reports a separate day-14 PSFS score with the number assessed. Participant separation and site independence need their own evidence. See results/clinical.csv and results/registries.csv.

## Reproduce the checks
Use CPython 3.15.1 in a local environment. With the runtime available, the first check needs only the standard library. The optional schema check uses fastjsonschema 2.22.3.

```sh
.venv/bin/python -B verify.py
.venv/bin/python -B verify.py --f04
```

The verifier checks the SHA-256 manifest, evidence references, all four CSVs regenerated in memory, diagram XML and seven focused tests. The optional flag also checks the Repository Standards F04 evidence format and definition identity. The run is retrospective. Replay uses the retained public metadata and reviewed summaries. It does not retrieve live pages, reconstruct the original Git diffs or rerun Workbench. The file inputs/parameters.json records fingerprints of the prior edition used here. The clinical query and PubMed matches are in inputs/pubmed.json. The two additional reports remain outside the locked five. Workbench responses are automated assessments of selected evidence. No human adjudication, scientific acceptance or publication is implied.
