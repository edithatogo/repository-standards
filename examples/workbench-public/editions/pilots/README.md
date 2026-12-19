# Workbench pilot replay
Open [the offline results page](index.html). It summarises a retrospective pilot. Only source links require a network connection. The two Workbench chats received public summaries. This packet stays local.

## Verify the frozen edition
Use CPython 3.15.1 and uv from an extracted copy. The first two commands suffice for all data checks. The last two add the unchanged Repository Standards F04 validator. The optional dependency may require a download. Use the explicit interpreter created here.

```sh
uv venv --python 3.15.1 .venv
.venv/bin/python -B verify.py
uv pip install --python .venv/bin/python fastjsonschema==2.22.3
.venv/bin/python -B verify.py --f04
```

[The run definition](evidence.json) binds the source revision of the validator, the input copies, the executable pilot and supporting files. [The inventory](SHA256SUMS) covers the packet except itself. Hashes detect changed copies. They do not authenticate a publisher or prove scientific validity.

## Review material
Copy the three CSVs under review into separate working folders for two readers. Only supply the decision rules in inputs/parameters.json and the primary public material. Keep this analyst page, the exploratory strata and all earlier answers separate. No reviewer has been appointed. Use dates and evidence locators. Keep unresolved disagreements visible.

- The 66 maintenance rows cover 53 changes at day 30 and 13 repeat observations at day 90. Review all eligible changes, including those with no references. A control still requires inspection of direct commits and other possible follow-up. Leave missing values blank and distinguish unknown from verified absence.
- The ten unordered report pairs and five outcome rows are development checks. Record the evidence for each relationship. A different paper can contain the same participants. Do not sum study sizes or count a single pooled paper as another cohort.
- Source metadata and first-pass results are under inputs and results. The original retrospective design is preserved alongside three exploratory extensions. Title screening uses the frozen keyword matches. Current base branches and available timestamps approximate historical state. Historical edits, unobserved cross-references and reopened intervals are limitations. The first prospective eligibility screen covers only the interval in inputs/screening.json. Nothing is scheduled.
- The status inventory counts section headings and marked plan tasks where present. Two Repository Standards index-only entries lack a plan.md. In Rare Venomics, generated milestone statuses are authoritative for readiness. Neither progress count measures scientific acceptance.

## Boundaries
No effect comparison, externally validated model, clinical use, runtime promotion, acceptance or publication is claimed. New pilot scripts are local. The shared evidence validator and schema are unchanged from the pinned public source. The diagrams describe the process. The generic lineage diagram describes the evidence format.
