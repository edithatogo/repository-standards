# Phase 1 exact-review continuation — 29 December 2026

This coherent SEC-11 increment starts from received main
`78471f88bd2aeba105cda200ef7a388800dadc28` (PR #742). The existing integrator is
the sole writer. Independent agents reviewed the new validator, integration,
finding context and immutable rule provenance read-only. No open PR was
observed at preparation. [Metadata](metadata.json) remains the readiness
authority; SEC-10 and SEC-12 retain their received status and SEC-11 stays open.

## Implemented review-evidence contract

The direct frozen-profile CLI accepts an optional tracked version-two review
declaration. The new `scripts/security_opengrep_review.py` validator binds:

- Verified engine name/version/bytes, original rule manifest and complete
  effective compatibility-transform identity.
- Producer implementation/configuration bytes, literal source scope and the
  complete selected source census, with both worktree and index equality.
- Every native finding at all severities through a complete identity census,
  with individual exact declarations for the producer-fixed WARNING/ERROR scope.
- A nonempty finding-specific rationale and a recorded review permalink.

Complete native execution and target/rule coverage must qualify first. Git
reads, index object sizes, declaration bytes and deadlines are bounded. An
unstaged or untracked declaration, missing/new/stale finding, changed native
metadata, changed input identity or omitted coverage receipt fails the evidence
action. Source and index identities are rechecked before accepting its counts.

The validator preserves every native result and the actual advisory count.
Its printed evidence contains no paths, native text, finding-derived hashes,
rationales or review URLs. It states `approval_verified: false` and
`gate_effect: "none"`: reference syntax is not independent approval. No common
report schema, `reviewed_count`, workflow, three-file artifact contract,
publisher setting, downstream pin or existing gate is changed. The shared
profile continues to include all imported implementation bytes in its
configuration identity.

The [operator contract](../../../docs/opengrep-reviewed-findings.md) defines
the strict declaration, CLI, identity encoding, privacy and admission boundary.
Actual finding disposition remains separate from implementing this validator.

## Immutable MIT reference established

The [complete concordance receipt](../opengrep_sast_20261120/evidence/immutable-reference-concordance-20261229.json)
compares all 68 frozen Qodana Python rules with the official GitLab repository
at `33f1b38cd66c74655cf5b12fc0e3dec303804fb9`. Each selected file and the root
licence have verified immutable byte/blob identities and MIT attribution.

All 68 canonical detection projections are identical. Two raw files match;
66 differ only in metadata. All 66 update OWASP annotations, and two also correct
CWE/description metadata: `exec` to CWE-95 and `urlopen` to CWE-918. No ID,
message, severity or detection field changes. The selected upstream is a valid
immutable source reference but supplies no additional detection logic.

This comparison used Python 3.12.16/PyYAML 6.0.3 for source inspection; it is
not the repository's Python 3.15.1 policy qualification. No upstream paired
examples or tests were read or run. No reference rule bytes were persisted by
the review and no rule bundle is updated here. Native metadata is part of an
exact finding, so the source comparison cannot transfer existing dispositions.

The other bounded source checks found no additional Python pack: the official
OpenGrep rule archive retains Commons Clause conditions, while Aikido's MIT
repository contains two non-Python rules. The earlier private registry capture
remains diagnostic-only. Historical registry rule bytes are still unavailable.

### Native immutable-reference qualification

The [native receipt](../opengrep_sast_20261120/evidence/native-reference-qualification-20261229.json)
binds local source `5d922e25c08370c5488e031166cd8348b78ff266` and the identical
published tree at PR #743 head `929da69d8a9a2dc4a883035c7da93085d16f58f0`.
It covers 666 tracked Python files (9,182,526 bytes), with worktree, index and
committed objects equal. Source and producer identities were rechecked after
execution. The reference's 68 MIT files and root licence were independently
reverified under Python 3.15.1/PyYAML 6.0.4; no upstream tests or examples were
acquired or executed.

| Evaluation | Rules | Files | INFO | WARNING | ERROR | Errors / skipped files / skipped rules | Wall time |
| --- | ---: | ---: | ---: | ---: | ---: | --- | ---: |
| MIT reference, first run | 68 | 666 | 53 | 100 | 1 | 0 / 0 / 0 | 14.167 s |
| MIT reference, repeat | 68 | 666 | 53 | 100 | 1 | 0 / 0 / 0 | 12.832 s |
| Frozen candidate | 68 | 666 | 53 | 100 | 1 | 0 / 0 / 0 | 12.458 s |

The reference repeated its complete native finding inventory. Reference and
candidate share three complete native identities; each has 151 distinct
identities. Removing only `extra.metadata` makes the complete result inventories
equal. This is exact-source detection concordance, not byte-identical report JSON
or transferable finding dispositions. Full reports contain differing timing data.

The pinned OpenGrep 1.33.1 binary used four jobs within one shared 300-second
evaluation budget. A fresh user/network namespace contained only loopback and
no IPv4 routes; metrics and version checks were disabled. The same reviewed
one-selector compatibility transform and strict diagnostic/output limits applied
to both sources. Total elapsed time was 40.129 seconds. Observed cumulative
maximum child RSS was 285,616 KiB, which does not measure simultaneous aggregate
process-tree memory. The largest reference report was 599,314 bytes and each
diagnostic report was 4,075 bytes.

Initial environment probes stopped before scanner execution because a net-only
namespace invocation was unavailable and interface/route inspection needed the
executor's `/proc` layout. A retry also encountered an existing scratch directory.
The final invocation used `unshare --user --map-root-user --net`; qualification
checks were preserved. All transient raw reports and diagnostics were removed.
The public receipt contains source/rule identities and counts, without native
finding identities or content. The original source-only concordance receipt
retains its own historical limits.

## Finding-context review

The current 101 WARNING/ERROR occurrences occupy 78 files, all byte-identical
between the original triage and received #742 tree. Independent source review
identified specific contexts for the reported matches: Git-format object
identities, verified module loading, the intentional authorized command
interface, parameter-bound SQL with fixed column names, inert scanner fixtures,
local manifest-bound XML, and constrained acquisition inputs.

These classifications are not executable dispositions. They do not authorize
blanket SHA-1, subprocess, XML or URL exceptions, and they do not assert that
regex command checks are a sandbox. The intended Bash interface and format-
required Git identities retain their existing semantics.

The fixed `/tmp/server.log` concern is qualified by its declared caller's fresh
container and private tmpfs. Three separate response-size hardening items remain
with their existing acquisition owners: `external_hold_recheck.py`,
`grype_scan.py` and `tooling/npm-cli/rebuild_distributions.py`. They are not
claimed fixed or waived by this source review. The frozen URL rule's CWE-939
label and upstream's corrected CWE-918 label are recorded distinctly; scheme
validation alone is not a universal SSRF assurance claim.

## Qualification and receiving

The focused optimized-Python run passed 44 tests. It exercised exact matching,
changed source/index/native identities, complete severity scope, duplicate and
stale declarations, bounded Git object reads, privacy and default behavior.
Independent report-contract review found no material defect; its suggested
strict missing-skip-receipt check is implemented and covered.
Independent operational review also required literal Git object interpretation;
all review-helper Git commands now disable replacement objects. Explicit
`--no-lazy-fetch` also makes an unsupported Git fail rather than silently ignore
an environment-only fetch restriction; local Git 2.56.1 supports it.

The pinned native engine completed all 68 rules on one inert Python control
with networking denied by a fresh network namespace. Two executions produced
identical whole-native finding identities: one WARNING declaration matched and
one INFO finding remained undisposed. The original native results and receipt
were unchanged apart from the separate evidence object. A third scan rejected
a stale declaration. The complete control sequence took 19.934 seconds under
Python 3.15.1; its review URL was an invented test value, not actual approval.
The private driver's first attempt failed while serializing its receipt;
that driver error was corrected and the complete sequence rerun successfully.
This is scanner/validator control evidence, not disposition of real findings.

Fresh authenticated settings inspection found no automatic Copilot review
rulesets and all displayed paid security-review additions, AI repository/PR
scans, AI-application scanning, Copilot Autofix and agentic autofix Off. No
settings were changed. Main and open PRs were rechecked against this base.

The final implementation source passed the 44 focused optimized-Python tests,
exact Ruff 0.14.10 and independent review. The corrected native control sequence
completed in 18.539 seconds with the same matched WARNING, undisposed INFO,
unchanged results and rejected stale declaration. The separate native reference
qualification above covers the complete central Python inventory.

The first committed candidate's full local target executed 4,443 tests in
242.036 seconds: 4,315 passed, 125 capability skips, two failures and one error.
All three unsuccessful cases are the unchanged AF_UNIX socket contract tests,
which encounter executor `EPERM` before bind. The first hosted Python quality
job separately found E402 in the helper import. The correction loads the helper
through the same explicit producer-file specification mechanism as the Qodana
adapter. It adds no lint exception. Final-source qualification and hosted
receiving cover that correction separately; earlier successful checks remain
historical. The final local target executed 4,443 tests in 233.694 seconds, again
with 4,315 passes, 125 capability skips and the same three AF_UNIX failures.

At published head `929da69d8a9a2dc4a883035c7da93085d16f58f0`, all applicable
hosted checks passed. The [hosted policy run](https://github.com/edithatogo/repository-standards/actions/runs/52430762157)
executed 4,443 tests under Python 3.15.1: 4,318 passed, 125 skipped, no failures,
errors, crashes or timeouts. All six socket contract tests passed. Its verified
`policy-test-result-52430762157-1` artifact is `18106284924`, archive SHA-256
`81ffd5352f61ea773817d9277b60e21226bcb21f78b6c4734ed86f126a8e0b93`.

Both static-profile artifacts were digest-verified and contained exactly the
common report, its canonical SARIF projection and metrics. Python covered
666/666 files with 154 findings and zero accepted dispositions. Workflow scans
covered 148/148 files, with 17 zizmor advisories and no ast-grep findings. No
optional publisher ran. This evidence is bound to the named implementation
head; the subsequent documentation-only reconciliation still requires its own
applicable hosted checks and protected receiving.

SEC-11 still requires the legacy coverage decision, independently admitted exact
finding dispositions and receiving-consumer evidence before replacement or
frozen-profile promotion.
This increment supplies the natively qualified immutable source reference and
reusable review evidence mechanism. It does not turn those prerequisites into a
completion claim, enable optional SARIF publication or commission estate rollout.
