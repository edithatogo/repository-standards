# Advisory validation scope and test efficiency

Status: F04 bounded candidate, disabled by default; issue #19.
No repository settings, managed workflows, profiles, release gates or
consumer repositories are modified or activated by this candidate.

## Contract

Use the smallest native development checks during implementation and
the complete existing acceptance gate on the exact receiving revision.
Measure actual test duration and runner time before optimising. Do not
reuse historical coverage or infer an executed check from path scope.

The reusable, dependency-free classifier in
[scripts/validation_scope.py](../scripts/validation_scope.py) is advisory.
It takes a complete NUL-delimited raw Git diff and separate exact path
allowlists whose consumers have been reviewed at the current base.
Only modified existing regular non-executable files can receive a
preview route. Unknown, empty, mixed, malformed, added, deleted, renamed,
mode-changed, duplicate or ambiguous records default to full validation.
Protected documentation, configuration, fixtures and resources are not
declared safe merely because they have a Markdown extension.

Capture the raw diff only from a trusted local public/synthetic checkout,
with a clean working tree, no untracked or ignored inputs, full verified
ancestor and candidate commit identities, and no hidden submodule changes.
Do not execute consumer content to classify paths. For example, after
checking those preconditions, use the following native Git invocation:

```sh
git diff --raw --no-abbrev --no-renames --no-ext-diff --no-textconv \
  --ignore-submodules=none -z "$BASE_SHA" "$HEAD_SHA" --
```

Pass the complete captured bytes to classify(raw, docs, python), where
docs and python are tuples of reviewed exact repository-relative paths.
The return value is docs, shadow or full. There is no merge decision,
permission, coverage, policy result or assurance claim in that value.
Do not use truncated or independently unverified caller-provided diff
metadata. Missing or uncertain scope must use the ordinary full gate.

## Documentation-specific validation

Review the actual content consumers, including build scripts, test
fixtures, prompt/skill instructions, governance, evidence and templates.
For reviewed prose edits, run the existing repository documentation lint,
whitespace/Unicode checks, link and relevant contract/consumer tests.
The existing reusable docs-ci workflow remains unchanged. All required
checks, including the existing complete policy suite on this repository,
remain required. Do not create a green placeholder or skipped success
for protected checks; no automatic workflow path filter is introduced.

## Python affected-test selection

Use maintained pytest-testmon only in an opt-in disposable environment
for pytest-based consumers. Seed a complete successful no-selection run;
compare selected test outcomes to a same-revision unfiltered oracle.
Testmon does not track arbitrary static-resource dependencies; shared
configuration, dependencies, subprocesses, generated/ignored resources
and uncertain scope need full validation. Keep cache and reports local
and never include credentials, private data, cloud cache or unreviewed
repository details. Pin dependencies and verify package bytes; do not
add testmon to every project's normal dependency environment.

The [rcagent pilot](https://github.com/edithatogo/rcagent/blob/38444f42d6d28e971fbd0b8af5c7f09d3c61c61f/quality/validation-pilot.md)
implements a candidate local shadow runner and documentation route.
Its hash-pinned testmon overlay is not runtime-qualified. This standards
increment transfers only the tested advisory scope classifier, not the
optional runner or dependency, and does not switch repository-standards
from its native unittest policy suite to pytest.

## Evidence, ownership and promotion

Source classifier Git blob 7a49e2ef2efa3b5e6d62a4bd1d0376d879a25f83
is byte-identical to the rcagent isolated prototype. Test blob
dd619e88dd7a39cff78033347210b92f03c7c1c8 adapts only the import to this
repository's existing PYTHONPATH=scripts convention. Seven native
unittest tests passed with Python 3.13.5 and Git 2.47.3, including real
Git diff and static-resource fallback. The source prototype was tested
with pytest; neither result is the full pinned Python 3.15.3 policy
suite, an independent review, a consumer canary or an estate deployment.

Before promotion require exact-head hosted checks, independent agent
review, receiving-main checks and consumer-specific non-Python/resource
negative controls, full node/outcome identity parity and repeated
same-revision timing. A missed regression or uncertain dependency
prohibits selection as acceptance. Establish an actual measured benefit
before proposing an approved contract change. Never remove a required
check or change a repository setting under this advisory increment.

Keep this work inside F04 #19; existing F03/F06, security, dependency
and integration owners retain their files and gates. The only owned
paths are this document, scripts/validation_scope.py and
tests/test_validation_scope.py. Roll back by reverting these new files.

## 4 December 2026 — first bounded deduplication

The [F06 free-router extension](../conductor/tracks/frontier_06_agent_assurance_20261113/free-router-fallback-20261204.md) retires its temporary PR qualification workflow after successful live metadata canaries, consolidating into the existing main-only surveillance workflow. This removes duplicate focused tests and external probes from the PR lane without weakening the unconditional policy gate. Exact source pins and independent receiving-main checks remain. General F01/PR full-suite deduplication and affected-test acceptance remain unqualified; see F04 plan and #19. Branch protection was inaccessible (403), so no protected check name or required full-suite execution is changed.

## 18 December 2026 — overlapping F01 PRs

Main ruleset 29688322 returned strict required checks `policy-gate`,
`Analyze (actions)` and `Analyze (python)` (GitHub Actions, app 15368).
`validate-policy` was not a fourth required context. On #563 both
[policy](https://github.com/edithatogo/repository-standards/actions/runs/50261668626/job/155021617097)
and [estate](https://github.com/edithatogo/repository-standards/actions/runs/50261668717/job/155021616981)
tested merge `a48b23b38c1ae8ab9774596cef42a75c533eec11` on Python 3.15.3
with the same native contract. Their validation steps took 159 and 185 seconds;
estate repeated 3,338 tests (181.610 seconds) before five schema tests
(1.036 seconds). This measures duplicate work, not wall-clock savings.

The [estate lane](estate-evidence-standard.md) keeps independent schema checks
on matching PRs. All five tests now also run in required full discovery,
including when estate path filters do not match. In a disposable copy, changing
the public schema's `additionalProperties` to true failed the same two tests via
standalone execution, discovery and the policy runner. No affected-test
selection or cross-run result reuse. If the required gate or common checkout
changes, restore unconditional estate discovery before relying on it again.
