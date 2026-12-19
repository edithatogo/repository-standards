# Proposed Workbench pilots
These are unsubmitted prompts for public research. The shortlist draws on 167 public repositories, including 106 non-archived originals. I checked the READMEs of 11 selected candidates on 17 December 2026 Brisbane time. The linked revisions identify the versions reviewed. The ranking reflects expected usefulness. Cost and time savings have not been measured.

## How to divide the work
Give Workbench a narrow public question and a fixed date. Have it return sources, competing interpretations and missing evidence. Keep the authoritative data, transformations, tests and decisions inside each repository. A second model reading the same selected passages is a consistency check. To test discovery, withhold the known answer and evaluate a fresh source family.

## First research pilot
[Global Medicines Atlas](https://github.com/edithatogo/global-medicines-atlas/blob/889402aac321ee280bbd3bc2d777ae62deeb6223/README.md) can test whether the same medicine has a different status by jurisdiction and indication.

> Use only official public Australian and New Zealand records available by 1 December 2026. Take one matched indication for trastuzumab in early breast cancer. Record molecule, formulation, indication, population, authority, jurisdiction, approval, public funding, restrictions, effective date, edition, URL and exact section. If an exact match fails, explain which field prevented comparison. Find one source that could overturn each proposed funding classification. Leave unreadable or unsupported fields unknown. Return an inline table. Do not provide treatment advice or use private files, contact anyone or publish anything.

Check the rows against dated source copies in the repository. Record corrections and minutes spent verifying. Extend only if the result adds verified information or saves review time without collapsing eligibility distinctions.

## First methods pilot
[searchright](https://github.com/edithatogo/searchright/blob/444c5199c0887c0259fe47c3d2545b5c6b877d6d/README.md) · [citeweft](https://github.com/edithatogo/citeweft/blob/9f3b7d50e291c0aa3a6893e79cb543dd2bb7e70f/README.md) · [sourceright](https://github.com/edithatogo/sourceright/blob/5c2081a62932f062ae1489b189fce37c810a7b65/README.md)

> Use public aggregate sources only. Find the primary article, supplement, registry results, protocol, analysis plan and secondary publications for BRAVO NCT04996264. For India at day 14, give the Patient-Specific Functional Scale score, actual number assessed, source locator, analysis population, time origin and allowed visit window. Separate planned data from reported data. Look for conflicting descriptors. Preserve missing fields. No participant records, private libraries, clinical advice, contact or publication. Return a compact inline evidence table.

Use the accompanying BRAVO table as a known check. For the real comparison, select another public study family before looking at the model response. Keep the expected results separate. Score unique eligible families, correct source locations, unsupported numerical claims and verification minutes. Searchright owns retrieval, CiteWeft owns extraction and Sourceright owns source verification. A human still reviews consequential claims.

## Second research pilot
[RareBurden Commons](https://github.com/edithatogo/rareburden-commons/blob/dc8ad0f1db8d1cf9f5e701cb9a6228929f5a8428/README.md) can test whether seemingly independent estimates reuse the same source.

> Use two public aggregate rare-disease burden estimates for one jurisdiction. Trace them to primary registers or surveys, year, catchment, denominator, age range, case definition and diagnostic grouping. Label source overlap as established, plausible, unresolved or demonstrably distinct. Supply the exact passages and a reason for each classification. Identify double-counting risk. Do not sum prevalence, infer participant identities, use patient records, contact anyone or publish anything.

Review the dependencies before combining estimates. Score how often duplicate sources and parent-child diagnostic categories are correctly held apart. See repository-options.csv for all 11 individual recommendations.
