# Candidate assembly and declared checks — 3 December 2026

Date: 3 December 2026, Australia/Brisbane.
Owner: F03/F06 coordination issue [#192](https://github.com/edithatogo/repository-standards/issues/192).
Source base: `abac676bf3e884229cf8ff421227af28bef98108`.
Status: **Local focused qualification and independent review complete; hosted source qualification pending; remote writer held.**

## Problem and scope

The existing candidate command produces an advisory native tree or bound JSON
replacement envelopes. Its conflict receipt does not assemble a repaired tree
or run independent consumer checks. A read-only audit also found that its
seven-character marker check accepted longer marker runs, and that its 128 KiB
limit on every blob prevented small repairs beside unchanged large files,
including files already present at this repository's source base.

This increment reuses the existing candidate, batch, installer and launcher. It
adds one verification module and retains the F03/F06 control-plane ownership.
There is no new model runtime, general plugin framework, repository discovery,
automatic enrollment, hook installation or remote writer.

## Implementation contract

- **Marker boundary:** input and candidate text reject Git-style marker lines
  with runs of seven or more characters. This includes the generic untrusted
  text-envelope boundary.
- **Unchanged large files:** only regular blobs whose exact path, mode and object
  ID match across ancestor, head and base may exceed 128 KiB during metadata
  inspection. Every native and assembled output must preserve those entries
  identically. No large content is extracted. Changed, added, deleted, renamed,
  aliased or mode-changed large files and oversized symlinks remain held. The
  original tree, object-store, capture, time and proposed-content budgets remain.
- **Complete assembly:** `scripts/merge_conflict_verify.py` binds the exact raw
  candidate receipt SHA-256 to separately supplied head/base identities and
  allowed paths, rederives the ancestor and native result, requires complete
  conflict-path agreement, and revalidates each replacement against its original
  blobs. Native index operations use a private temporary index to preserve the
  whole tree. Blob identities, final inventory and unchanged refs are checked.
  Local object creation is confined to the supplied disposable store; there is
  no checkout or ref update.
- **Declared checks:** `verify_candidate()` accepts a caller-selected trusted
  callable, a documentary identity label and exact required-check names. The
  callable receives the assembled tree identity, an immutable path/mode/kind/OID
  mapping and a bounded regular-blob reader. Its result must contain exactly the
  declared names with actual boolean values. Missing/extra checks, false results,
  type substitutions, exceptions and changed refs fail acceptance of those checks.
- **Assembly-only CLI:** the standalone command and installed `assemble`
  subcommand accept `--repo`, `--head`, `--base`, `--allow-path`, `--candidate`,
  `--candidate-sha256` and `--output`. They do not accept a validator command or
  module and never load verification code from consumer inputs. Seven installed
  payload files and eight source/bootstrap files include the new module; a new
  pinned installation is required for this source revision.

The callable API is trusted in-process Python, not a sandbox. Its supervisor
must provide isolation and an execution deadline; the bounded blob-reader
interface does not restrict arbitrary Python supplied by that trusted caller.
The reader allows at most 64 calls and 4 MiB returned in total, retaining the
128 KiB per-blob limit. At most 32 checks can be declared. Caller-provided labels
and matching digests are documentary identity, not authenticated provenance.

Both assembly and declared-check reports retain independent-verification
requirements. `consumer_suite_verified`, `sandbox_qualified`,
`remote_freshness_verified`, `evidence_authenticated`, `write_authorized` and
`merge_authorized` remain false. The declared-check report also keeps
`verifier_identity_authenticated=false`; `checks_passed` only describes the
explicitly supplied checks. No consumer syntax/lint/test/security suite is
automatically selected or qualified.

See the [operational guide and examples](../../../docs/merge-conflict-workflow.md#candidate-assembly-and-declared-checks).

## Qualification record

The original marker-width and unchanged-large-file RED cases are retained in the
local integration handoff. The focused regression scope includes real Git
conflicts, large unchanged files inspected without content extraction, changed
path/mode/alias refusal, complete output preservation and a native conflict-marker
blob exceeding 128 KiB even though all three source blobs individually fit.

The combined canary defines 24 checks, retaining the original 18 and adding six.
Its installed form dispatches three batch and two assembly commands; the six
existing batch checks and assembly-specific additions qualify those installed
transports. The trusted verification callable remains a direct fixed-source
call. An independent three-path oracle includes head-only and base-only files;
the CAS transaction consumes the verified assembled tree and rollback checks the
exact original head tree. `assembled_tree_sha` and `candidate_commit_sha` identify
those local objects in the receipt. These are fixture-specific checks, not a
consumer-suite qualification.

| Evidence | Current status |
| --- | --- |
| Canonical Python 3.15.2 focused tests for the combined source | 157 tests passed in 14.437 seconds. Includes all repair, candidate, batch, verification, installation, canary, model-policy and workflow tests. |
| Complete policy suite and any capability failures/skips | 1,351 tests in 43.588 seconds: 1,306 passed, 39 existing capability skips, five failures and one error caused by the local environment; all six reproduced on the unchanged base. This is not a passing full-suite receipt. |
| Installed-form assembly transport and independent declared-check oracle | Installed canary passed with all 24 checks, three batch and two assembly invocations, seven payloads and installation cleanup. The final source-bound CLI receipt is recorded with the published PR. |
| Independent automated behavior/security review and finding closure | Complete, with no remaining blocking finding. One applied-content digest mismatch was reproduced and corrected with a regression test. |
| Exact source commit, hosted checks and receiving-main receipts | Pending publication and reception |

Focused log SHA-256:
`e8eb6a8ccffa4d1707815d2f0a4c9a751e5249273d7c820d30300628283e1e09`.
Full-suite log SHA-256:
`a04004fbf98ab4f09e8d48d0092bfca9982b24a4a8af13d0a341b2a3f3c370e3`.
Unchanged-base reproduction log SHA-256:
`b41ad763f134f7d165ca5463df45144028325a7d4404281f4b448fd7a6736fac`.

The environment prevents Unix socket creation in three
`test_offline_dlp_socket_contract` cases. Three `test_offline_trusted_python`
cases fail before the scanner wrapper starts: the fixture's temporary Python
symlink cannot locate this relocated runtime's standard library. The same
nine-case baseline probe at `abac676bf3e884229cf8ff421227af28bef98108`
reproduced all five failures and one error. No tests were skipped, weakened or
changed to conceal these limitations. Hosted full-policy acceptance remains
required. The 39 existing capability skips are not executed scanner evidence.

Independent review caught `candidate_sha256` describing the separate direct
repair proposal while CAS consumed the batch-verified tree. A differently
formatted but semantically equivalent proposal reproduced the mismatch. The
receipt now hashes the exact raw `state.json` blob from the actual candidate
commit. Its RED log SHA-256 is
`8e9f623091bea5f792bf4cc0c5958c5b7db412894472d2b6d4e21c1078153e74`;
the focused GREEN is
`60221f8839541fdc5ff9bd8be7b57bb2362e6e7126f50cc61407a57183fb8c61`.
The independent reviewer also reran this regression successfully. Compile checks
and whitespace validation passed.

At initial PR head `53937445c92493a9a68d730e0a529b51c4efcdf9`, the
[hosted policy run](https://github.com/edithatogo/repository-standards/actions/runs/46903162794/job/143538023033)
passed all 1,349 tests with 39 existing capability skips and no failures. The
[qualification job](https://github.com/edithatogo/repository-standards/actions/runs/46903162918/job/143538024702)
passed 160 focused/preparation tests and the installed 24-check canary. Its
[artifact](https://github.com/edithatogo/repository-standards/actions/runs/46903162918/artifacts/15616357529)
bound all 14 source files to test-merge commit
`84d4596d1c5aee792f492a388523fb67861ea9d4`, whose tree
`0e29fa6f514a4c999fc7a96c35bddc46ab0f5f4b` matched the reviewed PR tree.
These results establish that the six local environment failures did not occur
in that hosted environment; they do not qualify the subsequent source change.

[Automated review](https://github.com/edithatogo/repository-standards/pull/271#discussion_r4771129684)
then identified that the callback exception boundary collapsed fixed blob-reader
refusal codes into `verifier_failed`. The follow-up preserves only the two
allowlisted reader codes in a held report, keeps arbitrary callback messages
private and still checks refs after the failure. Two behavioral RED cases
reproduced the reason loss (log SHA-256
`91193408d7663ae00aacce1d2e6bd60d40d0ee1150bbc089dc91ef46df3670fc`).
Both now pass, including a simultaneous ref change and a private callback
exception; independent review reran both successfully. The final source head
requires fresh hosted qualification, recorded in [PR #271](https://github.com/edithatogo/repository-standards/pull/271).

Qualification must cover raw-receipt substitution, changed source/native identity,
incomplete conflict replacements, protected paths, assembled tree integrity,
malformed verifier contracts/results, bounded reads, sanitized failures and
unchanged refs. Installed execution must bind the new payload/source closure and
retain its existing isolation, tamper, runtime-identity and private-output guards.
Previous successful runs and historical canary counts do not qualify new bytes.

## Remaining operational gates

The next step is a qualified supervising runner for each consumer's authoritative
syntax, lint, test and security checks, with trusted check selection, process
containment, deadlines and exact candidate/base binding. The existing triage
producer still does not invoke a repair/verification/retry pipeline, and the
candidate commands do not establish remote freshness.

F01 authorized inventory, F02 protection evidence and
[#24's scoped GitHub App transaction/rollback canary](https://github.com/edithatogo/repository-standards/issues/24)
remain independently owned prerequisites for write activation. The opt-in
`standards_check` pilot and registry-directed rollout follow those receipts.
Model/runtime/asset admission remains separate; this increment executes no model
and adds no generate–validate–retry loop. Mandatory human approvals remain zero;
existing automated checks and protection requirements are preserved.
