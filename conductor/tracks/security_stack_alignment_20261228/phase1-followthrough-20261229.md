# Phase 1 follow-through — 29 December 2026

This increment continues the existing security-stack package from main
`aad7b397f8d818305917c0655f37400a0b8b79ac`. The integrator is the sole writer;
independent agents reviewed reporting, verifier changes, and reference evidence
read-only. No overlapping open PR was present at preparation. The track's
[metadata](metadata.json) remains the readiness authority. SEC-10 and SEC-12's
received artifact/local route remain complete; SEC-11 remains open.

## Delivered corrections

### Admit only completed reports to the optional publisher

The prior root publisher condition accepted any retained artifact, including
receipts written for execution or coverage failures. Requiring a successful
core job would also exclude valid findings from a completed blocking scan.

The existing report CLI now has a `completed` action. It uses the same bounded
reader and canonical validation, returns zero only when every supplied report
records completed execution, and rejects N/A, error, missing and malformed
inputs. It does not independently attest the expected profile or source; the
trusted profile runner owns those checks.

The composite retains its ordinary artifact and gate outputs. Its additive
`publication-artifact-id` requires exact scanner exit 0 or 1, complete validated
reports, and successful artifact retention. Both root publisher jobs consume
only this output. Complete blocking findings remain publishable while their
core gate fails. The existing same-run artifact ID, digest check, three-file
artifact contract, seven-day retention, and separate upload permissions remain.

No setting is activated. Optional publication still needs category/owner
migration, source-aware fingerprint qualification, configured rule catalogs on
clean runs, and native analysis readback. Existing artifact-only consumer and
starter callers need no new secret, permission, input or repin for this fix.

### Keep verifier checks active under optimized Python

Frozen-profile triage identified nine verification conditions implemented with
Python `assert`: two npm acceptance checks, three model-discovery self-test
checks, and four repository-hygiene self-test checks. Explicit failure branches
now preserve these decisions under `python -O`. Failed npm command receipts are
retained before raising; failed acceptance conditions are never appended as
passed. Self-tests raise before printing success. The model helper remains a
local advisory helper with no model execution or provider activation.

The focused Python 3.15.1 optimized run passed **37 tests**, including actual
composite-shell execution against inert scanner outcomes, the real report
validator, caller exit-code enforcement, npm failure receipts and self-test
failure paths. The npm checks use mocked command results and invoke no Node,
npm or network operation. Independent source review found no material issue.
The first shell-fixture attempt exposed a relocated-interpreter test setup
problem; invoking the actual interpreter through a test shim corrected it.

```sh
PYTHONPATH=scripts:tests .venv/bin/python -O -m unittest \
  test_npm_verifier_failure test_local_hermes_scripts \
  test_security_static_workflows test_security_reports -v
```

The final candidate still requires the repository's complete policy target,
native profile qualification, independent final review, required hosted checks
and normal protected receiving. Focused tests do not substitute for those gates.

The first full local run executed 4,425 tests in 213.477 seconds, with two
failures, two errors and 125 capability skips. One error identified the npm
helper's old checksum in `backport-manifest.json`; this increment updates that
identity to the independently reviewed verifier bytes and rechecks starter
collection. The other three unsuccessful cases are the unchanged Unix-socket
contract tests: this executor denies socket creation with `EPERM`. Preserve
those results and require the complete hosted gate, including those tests,
before receiving. No test is disabled or relaxed to accommodate the executor.

## SEC-11: concrete comparison and unresolved prerequisite

The owning OpenGrep track retains the sanitized
[source-bound comparison receipt](../opengrep_sast_20261120/evidence/prospective-comparison-20261229.json).
It compares the existing MIT supplement with a privately acquired, prospective
registry snapshot on the same 663-file source inventory. Evaluation occurred
with network access denied; acquisition was separate.

| Observation on the original source snapshot | Prospective registry capture | Frozen MIT supplement |
| --- | --- | --- |
| Rules loaded / expected | 151 / 151 | 68 / 68 |
| Files scanned / selected | 663 / 663 | 663 / 663 |
| Parser errors / skipped files / skipped rules | 0 / 0 / 0 | 0 / 0 / 0 |
| Findings | 90: 69 WARNING, 21 ERROR | 163: 100 WARNING, one ERROR, 62 INFO |
| Repeated prospective execution | Same 90 coordinates in both runs | Existing frozen-profile qualification remains separate |
| Elapsed seconds | 49.864 and 44.091 | 11.391 |
| Maximum single-child RSS | 471,408 and 529,756 KiB | 284,092 KiB |
| Rule rights observed | All 151 declare Semgrep Rules License v1.0 | MIT bundle with recorded provenance |

The prospective pack's SHA-256 is
`fe02c5825aed72db1cfd630f1c58c58e11ce12ab95fcaf92c98c90c81d908b76`.
It is not an admitted open-source deployment input and its rule bodies are not
published here. The receipt is diagnostic evidence, not a replayable public
rule archive. The two inventories have no shared exact rule IDs or complete
canonical rule objects; two raw matching structures correspond. These facts
do not establish general coverage equivalence or transferable dispositions.

Retained historical and current consumer run artifact lists did not supply
resolved registry bytes. A surviving diagnostic archive contains Qodana rule
metadata, not the missing registry configuration. Historical parity stays
unavailable. This comparison's explicit target selection also differs from
the incumbent directory scan's default ignores. Neither scan is a disposition:
all findings remain visible, including the original 101 WARNING/ERROR
occurrences in the frozen baseline.

The remaining prerequisite is an **admissible immutable reference/candidate
pair**, rights appropriate to each use, complete rule/parser/target coverage
review, individual exact native-finding dispositions, and receiving-consumer
qualification. A restricted private copy, smaller rule count, zero parser
errors, or a successful scan cannot substitute for that acceptance. Preserve
the incumbent blocking registry gate and advisory frozen profile meanwhile.

## Receiving and operational boundaries

Fresh authenticated settings inspection on 29 December found no automatic
Copilot review rulesets. The displayed credit-consuming review additions,
repository/PR AI scans, AI-application scan, Copilot Autofix and agentic autofix
were Off. Settings and branch protection were not changed. Current main and
open candidates must still be rechecked before publication and receiving.

The owned implementation paths are the static composite, its two root callers,
the report helper and focused tests, the three verifier helpers and their tests,
and the two linked Conductor records. The connected acquisition bounds and
offline-runtime log noted in triage remain with their existing capability
owners; this increment does not silently alter those profiles. Phase 2 and
Phase 3 remain outside this Phase 1 correction.
