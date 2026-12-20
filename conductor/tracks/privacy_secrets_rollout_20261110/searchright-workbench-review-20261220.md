# SearchRight Workbench exact privacy review — 20 December 2026

Status: local candidate qualification; hosted and receiving gates pending.

## Work package and ownership

One bounded producer increment starts at
`21c97b2d69c622dde35599423f75c673e9c6e96d` for four source-qualified public
literature fields in SearchRight PR #866. The [source review](../../../privacy/searchright-workbench-review.md)
records the original failed job, actual native identities, immutable original
and current consumer sources, source roles and runtime compatibility.

Open producer PRs #619 and #620 were inspected before editing. PR #619 was then
received, and this branch was fast-forwarded to current producer main
`700caf123209bfbdd0fe12458e6c0f9c14c92aee`, preserving all six received CTW
paths. PR #620 still owns its separate retained-secret reviews, shared plan
and scanner changes; it does not own this exact privacy registry increment.
Maintenance PRs #621 and #622 and the newer typesetting documentation PR #623
have separate paths. A fresh owner inventory confirmed no overlap with these
six files; PR #620 remains with its own writer. One contributor owns this
six-file candidate, and root remains integrator. A separate note avoids
overwriting the shared plan currently owned by other active producer work.

Changes comprise four privacy records, their linked protocol/source review,
one native test module, one public free-runner qualification workflow and this
note. Every earlier privacy record, the size cap, all scanners and the complete
consumer archive remain unchanged. Consumer adoption is a separate acceptance
boundary after protected producer reception.

## Evidence

- [x] Read current AGENTS, owning track and exact-span review protocol; inspect
  current main and open candidates for overlapping writers.
- [x] Independently establish bibliographic/numerical roles without copying
  matched source values or reading sealed-label files.
- [x] Use the unchanged hash-locked native scanner under the current producer's
  CPython 3.15.1 runtime; observe the actual four complete identities.
- [x] Preserve the test-first failures: missing inventory and real replay still
  blocking before entries exist. The initial 10 tests passed without skips.
  Independent review found and verified repair of a requested-canary missing-
  native-capability false green. The repaired module's 11 tests passed
  independently with no skips in 14.259 seconds on the actual immutable source.
- [x] Reconcile the exact four selected blobs: base 4 blocking/0 reviewed/2
  advisory; candidate 0 blocking/4 reviewed/2 advisory, with 4/4 files scanned,
  no coverage gaps and no omitted findings.
- [x] Keep all eight coordinate mismatches per identity, changed-blob, alternate-
  path, staged, sensitive-profile and native neighboring-identifier controls
  effective. Reject incomplete or altered observations before receipt output.
- [x] Independently review source roles against the three primary NLM records,
  prior-record preservation, observer delegation and all native controls.
- [x] Run documented full policy discovery, native privacy and secret suites,
  and changed-path preflight; record real results and capability skips below.
- [ ] Complete independent source review and actual published-head producer
  policy, privacy behavior, shared-action and exact-source canary checks.
- [ ] Receive through ordinary protected producer integration; separately repin
  SearchRight and observe its actual receiving privacy and integration results.

## Validation results and remaining hold

| Validation | Actual result |
| --- | --- |
| Exact-source native module | 11 passed, no skips; independently reviewed |
| Full policy discovery | 3,716 run; six failures, two errors, 67 skips; 592.072 seconds |
| Native privacy suite, with Workbench source requested | 98 passed, no skips; 48.412 seconds |
| Native secret suite with verified Gitleaks 8.30.1 | 80 run; 75 passed, five pinned-source canaries skipped; 110.756 seconds |
| Original eight failing cases, corrected private runtime | Five passed; two failures and one error from Unix-socket creation `EPERM`; no skips |
| Unchanged main socket controls | The same three cases reproduce the same `EPERM` restrictions from an immutable archive of main `700caf1` |
| Corrected preflight | Passed; exactly six changed paths, official Conductor origin and pinned commit verified |

The full policy interpreter intentionally lacks Presidio: 50 tests skipped for
that capability, and six Workbench tests lacked a requested source canary. The
separate 98-test native privacy suite exercises the shared scanner and all six
requested Workbench source methods; other optional capabilities retain their
own dedicated qualification.
The other full-policy skips comprise five external pinned-source canaries,
two OpenGrep canaries, one typos canary, one macOS-only test, one optional APM
pilot and one starter pytest qualification. The five secret-suite skips require
their other repositories' dedicated immutable source inputs. No skip was added
to conceal a failure.

The original policy failures are retained: one unchanged three-second Conductor
runtime deadline expired, three socket tests failed at the platform's socket
creation syscall, and four interpreter-wrapper/receipt tests could not locate
the standard library through secondary executable aliases. The Conductor case
passed its unchanged isolated replay. Captured wrapper stderr confirmed the
same missing `encodings` / compiled `/install` fallback as the receipt test.

Repository CI requires a private copied interpreter. The bounded local remedy
kept regular, independently owned, single-link executable copies with the exact
Python 3.15.1 binary digest. A fresh private runtime also carries a copied
standard library, so secondary aliases retain an isolated valid startup.
All 940 installed dependency files were verified byte-identical; source,
original private runtime and shared base bytes/metadata remained unchanged.
No `PYTHONHOME` override, shared interpreter mutation, isolation-flag removal,
assertion change, timeout extension or product-code change was used.

The same eight tests were replayed with a short task-owned temporary path and
the added bytecode environment variable removed. The five non-socket cases
pass under the corrected private layout; the three socket cases still fail
before bind. An independent extraction of the unchanged main test and security
package reproduces those three failures. This remains a hosted-execution hold,
not a completed full-suite pass. The prepared draft must pass current hosted
policy, action/Python analysis, privacy behavior and the dedicated native
canary before protected reception.

Initial preflight also correctly reported an uninitialized Conductor submodule
and included already-received CTW paths because `origin/main` was stale. Normal
tracking refresh and the documented submodule sync/update restored the official
`https://github.com/gemini-cli-extensions/conductor.git` origin at exact Gitlink
`7a5c560a4fdf5297be58594cc37527eb12790272`. Corrected preflight passes its isolated
tests, workflow hygiene, all four Conductor coherence checks and compilation/
whitespace checks. No tracked submodule or policy declaration changed.

## Reproduction

Install policy tooling using the hash-verified Python 3.15.1 commands in the
root README. The required full target is:

```sh
PYTHONPATH=scripts .venv/bin/python -m unittest discover -s tests -v
```

The local policy virtual environment is outside the source checkout, so invoke
its Python path in place of `.venv/bin/python` without changing the target.
Native commands after `bash privacy/install.sh` are:

```sh
PYTHONPATH=scripts:tests SEARCHRIGHT_WORKBENCH_REVIEW_ROOT=/path/to/immutable-source \
  /path/to/privacy-guard/venv/bin/python -m unittest test_privacy_searchright_workbench -v
PYTHONPATH=scripts GITLEAKS_BINARY=/path/to/privacy-guard/bin/gitleaks \
  /path/to/privacy-guard/venv/bin/python -m unittest discover -s tests -p 'test_privacy*.py' -v
PYTHONPATH=scripts GITLEAKS_BINARY=/path/to/privacy-guard/bin/gitleaks \
  /path/to/privacy-guard/venv/bin/python -m unittest discover -s tests -p 'test_secrets_*.py' -v
/path/to/policy-venv/bin/python scripts/agent_preflight.py --changed-only
```

The immutable source Git database must contain both consumer commits listed
in the source review. The checked-in qualification workflow provides the
exact public source fetch and current pinned installer/runtime steps.

The first full-policy attempt was interrupted when producer main advanced
and independent review required the canary repair. It is retained as partial
old-tree evidence and is not counted as a completed qualification. Low shared
disk space then exhausted a subsequent workspace-backed attempt; its partial
log and failed receipt are also retained. The complete run above used a
task-owned `/tmp` location for logs and temporary files. Only this task's
finished installer build/cache and generated bytecode cache were removed;
source, verified wheels, original native runtimes and evidence were preserved.

Local logs and safe aggregate receipts retain runtime, source, counts and
skips. They do not count as hosted execution or consumer acceptance. The
full receiving range can retain advisories or unsupported content beyond
this four-blob review. Benchmark methodology, sealed labels, broader rollout,
publication and scientific gates keep their existing ownership.
