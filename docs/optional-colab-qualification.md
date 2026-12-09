# Optional Colab qualification preflight

**Status:** proposed F04 source increment; no hosted execution, live Colab
admission, consumer deployment or expenditure authorized by this change.
The [manual workflow](../.github/workflows/colab-qualification-preflight.yml)
replays the existing credential-free contract suites at one immutable,
reviewed source revision. It does not install the Colab CLI or TorchTPU,
authenticate to Google, request a runtime, modify the Liquid fork, or
run a real accelerator workload. No new default or required CI check,
managed-file enrolment, schedule, PR trigger, OIDC permission, or secret
is introduced. Existing policy/security workflows still review the PR.

## Reuse and provenance

| Prior work | Reuse / boundary |
| --- | --- |
| [F04 research evidence](research-experiment-evidence-standard.md), [#19](https://github.com/edithatogo/repository-standards/issues/19), [#21](https://github.com/edithatogo/repository-standards/issues/21), [#371](https://github.com/edithatogo/repository-standards/pull/371) | Existing evidence and qualification contracts; no second schema or rollout. |
| [Liquid fork PR #5](https://github.com/edithatogo/liquid-finetune/pull/5), [receiving run](https://github.com/edithatogo/liquid-finetune/actions/runs/47845704741), [pinned runbook](https://github.com/edithatogo/liquid-finetune/blob/43b8ae016f57a61779b6a6916c8625f49efa9f3c/fork-qualification/README.md) | Reuse the three standard-library fake-boundary suites (historically 45 orchestration, 11 lifecycle and 8 source-evidence tests); historical runs do not qualify new workflow bytes. |
| [Colab public lifecycle PR #260](https://github.com/googlecolab/google-colab-cli/pull/260), [allocation report #273](https://github.com/googlecolab/google-colab-cli/issues/273), [capacity notice #6377](https://github.com/googlecolab/colabtools/issues/6377) | Use maintained interfaces when qualified; don't vendor a second client or treat eligibility as availability. |
| [Liquid #62](https://github.com/Liquid4All/liquid-finetune/pull/62), [#63](https://github.com/Liquid4All/liquid-finetune/pull/63) | Pending runtime architecture and split isolation; native TPU integration is separate from this workflow. |
| Existing Liquid Q4 research workflow | Different CPU/model research question; do not alter or trigger it. |

[Hosted CPU](https://github.com/edithatogo/liquid-finetune/actions/runs/47809802980)
and [T4](https://github.com/edithatogo/liquid-finetune/actions/runs/47878857591)
smokes executed and verified exact release in the fork. V5E1 public
create/delete was lifecycle-only; V6E1 RPC 4 had unverified historical
release. These are prior fork receipts, not evidence of this workflow or
end-to-end Liquid training.

## Optional manual use

After receiving-source qualification and review, an owner can set the
repository variable `COLAB_PREFLIGHT_ENABLED=true` and dispatch **Optional
Colab qualification preflight** on the central repository's `main`. No
input, Google credential, quota project, environment or CU balance is
required. Runs are serialized; only first attempts are admitted. To
disable it, remove the variable. Do not enable or dispatch it merely
because the PR merges. The workflow pins the source and action SHAs,
checks checkout identity, records the observed Python 3.12 patch version,
clears the environment for the three fixed, timeout-bounded tests and
does not install packages or run caller code. Egress audit is not network
isolation; the pinned source/actions and hosted runner remain trusted
dependencies. Review pin updates before adoption.

```mermaid
flowchart TD
    A[Manual dispatch on central main] --> B{Explicit opt-in and first attempt?}
    B -->|No| C[Skip without provider access]
    B -->|Yes| D[Checkout reviewed immutable public source]
    D --> E{Exact source identity?}
    E -->|No| F[Fail closed]
    E -->|Yes| G[Run three fake-boundary suites with timeouts]
    G --> H{All pass?}
    H -->|No| F
    H -->|Yes| I[Credential-free preflight evidence only]
    I -. separate reviewed consumer acceptance .-> J[Protected live Colab experiment]
```

## Separate live consumer workflow — design and hold

The existing fork owns its protected request, credentials, exact-tree
CPU evidence gate, serial allocation, and teardown. Do not call or copy
that branch-specific workflow from the central repository. Live
portability is a separate reviewed consumer change: first verify a
maintained CLI/public API path and hash-locked dependency closure; review
the credential scope, rights/retention, independently enforceable spend
limit, source identity, concurrency and recovery; pass credential-free
tests on the exact consumer head. Privileged jobs must be restricted to
a reviewed source and protected environment, never untrusted PRs or
arbitrary caller code. No automatic fallback, retries, or deletion of
unowned runtimes. Unknown allocation or release stops further
experiments until reconciled. The existing fork's immediate account-net
CU observations are not attributed billing or a hard spending cap.

```mermaid
flowchart TD
    A[Separately approved consumer and exact source proof] --> B{Fresh budget, eligible spec and empty inventory?}
    B -->|No or unknown| X[Stop without creation]
    B -->|Yes| C[One named public create with request ID]
    C --> D[Bounded operation polling]
    D --> E{Exact owned runtime verified?}
    E -->|Refusal or uncertainty| F[Record safe error and reconcile privately]
    E -->|Yes| G[Fixed bounded synthetic computation]
    G --> H[Delete only exact owned runtime]
    H --> I{Release independently verified?}
    I -->|No| F
    I -->|Yes| J[Record attempt and sanitized receipt]
    F --> K[Hold; no automatic retry]
```

This is a proposed operating design, not an executed central live
workflow. See the official
[create API](https://developers.google.com/colab/api/reference/rest/v1beta/runtimes/create)
and [operation lookup](https://developers.google.com/colab/api/reference/rest/v1/operations/get).
The existing F04 evidence contract applies: preserve exact source,
attempt IDs, results, unknowns and release evidence; withhold private
identifiers, credentials, balances and raw responses. For a material
scientific pipeline, retain the version-bound BPMN/Mermaid/ER sources
required by that contract; the two diagrams above describe only this
preflight and proposed operational control flow.

## Acceptance

The new static contract tests exercise the actual workflow YAML,
first-attempt gate, immutable action/source pins, credential boundary,
fixed test invocation and Bash syntax. Run the central repository's
documented full policy suite on Python 3.15.2 and resolve relevant
security/quality findings before merge. A subsequent explicit manual
dispatch is needed to qualify actual hosted replay; neither PR checks
nor a source merge prove it. Live portability remains held. No upstream
posting or other campaign ownership change is authorized.


## 9 December — published wheel closure candidate

Refs [#21 evidence handoff](https://github.com/edithatogo/repository-standards/issues/21#issuecomment-7535560252),
[#389](https://github.com/edithatogo/repository-standards/pull/389) and
[rcagent #240](https://github.com/edithatogo/rcagent/pull/240). Keep the
manual credential-free preflight unchanged. The new
[PR-only canary](../.github/workflows/colab-wheel-lock-canary.yml) is a
separate bounded dependency-acquisition experiment, not a live Colab
provider job. It has no default-branch push, schedule or manual activation,
no new required check, credentials or write authority. Use the existing
hosted infrastructure once to address the local resolver's unavailable
Python 3.12, package cache and network. No parallel scheduler, model
runtime, dependency manager or wheel-verification implementation.

The official v0.8.1 tag at e8c602a92302388b72ee2af14549ece191826757
declares jupyter-kernel-client==0.9.0 but its development lock
c9dcd2465fc287370cf49ef80ca620dbcd2fed63 records Git-sourced 0.8.0.
The historical CPU and T4 installation logs (jobs 146597384491 and
146838451926) contain identical 59 installed versions. The pure
[observed pins file](../tooling/colab-cli-0.8.1-observed-pins.txt)
is the prior constraints candidate with the four explanatory comment
lines removed. It is not yet a complete dependency graph or admitted
hash lock. Its SHA-256 is
4988395f2c718d4d24b299de0af4c9a740852df5c9eda4a089fc394d7cb6d0cd.

Resolve the published CLI root with native pip binary-only download and
these fixed version constraints in the existing qualified Linux/amd64
Python 3.12.16 image (manifest
1475c4f5b6bcb7d35e57661d6f5d7429ec4041275633c15f2b49350ac898276d,
configuration f4a31709c79ea38eafccf1234211e87d36625b5f9752d3df28319b43b48c0f23).
Acquisition permits public registry network access, with no secrets or
provider authentication passed into the container. The read-only root,
nonroot UID, dropped capabilities, bounded memory/PIDs/CPU/scratch and
timeouts follow the existing NLI canary. Egress auditing is not network
isolation. No package installation or import. Reuse unchanged
`scripts/nli_wheel_lock_candidate.py` (blob
df9d85dfdb4cb3c613b8d30285b8bf17ad712a14) for exact wheel inventory,
byte/size/SHA-256 matching against separately acquired PyPI release
metadata, yanked-file refusal and native resolver report verification.
Hold any difference from the historical 59-pin inventory; do not
silently add missing or remove unexpected dependencies. A separate
network-disabled read-only container performs the native hash-required,
no-index, binary-only dry run against the acquired wheelhouse.
No runtime imports, GPU/TPU allocation, clinical data, secrets,
publication, model or production qualification. Artifact contains
candidate lock, safe wheel metadata and stage receipts, not wheel
payloads or raw provider reports. A passing acquisition/resolution
receipt is not independent publisher attestation, vulnerability/rights
acceptance or live consumer qualification.

Local test-first RED: missing new module, exit 1, log SHA-256
40188eeaf94d3a620c6acd326301c7c89f7df2632d8831f4283889afe2718919.
GREEN: three focused methods passed, including 59 synthetic wheel
fixtures with fake public release metadata, rejection of changed
pins, tampered lock, incomplete report and missing wheel, plus static
workflow boundary and Bash syntax checks. Python 3.13.5; existing
shared helper reconstructed byte-for-byte, command
`PYTHONPATH=scripts python -m unittest discover -s tests -v` in the
isolated reconstruction. GREEN log SHA-256
2b475d68f4550d651577c2d06856ab12d6a9daf7b9d9357fa6e27e2c734bb8fe.
No actual wheel acquisition, Docker run or full locked suite locally.
Exact tested new source/test/workflow/pins blobs:
0ab8bc64dc13e41b01c80f8688e7a8571cc344b5,
1ebc1b791b1e3d952472b0cf0a724b9c8b593fe1,
501b4957a4119b1a0c358d22a85fdd70dee44437,
cadb26aa0fbd4d6dd288c7bb7e9d217a8caf9365.
Full hosted policy/security and actual canary receipt, independent
review, publisher provenance and vulnerability dispositions remain
separate gates. No changes to existing Colab preflight or NLI paths.
All five other open central PRs have disjoint file inventories at this
base. The candidate is intentionally limited to this one public
published-wheel environment; reuse the shared verifier for any later
reviewed environment rather than generalising this historical experiment.


## 9 December — installed CLI smoke and advisory audit continuation

The original [#397 wheel-only run](https://github.com/edithatogo/repository-standards/actions/runs/48196341270)
passed all four workflows at a5f2b62574573cc198bf6d4c4dbdb8acf7927d11;
the 59-wheel artifact 16232977538 was independently checked. Preserve
that historical evidence: it did not install or execute the target
packages. The exact 5,817-byte candidate lock from that artifact is
now retained in
[tooling](../tooling/colab-cli-0.8.1-linux-amd64-py312-candidate.lock)
with SHA-256 2af19707cf2b664792c6fe5366a45c81d2257c22ff096a74c864260f9eaaa8a5
and Git blob 89ed373b4aab51d1b6bf406542423eca57dd17ab.
Acquisition now requires the previously observed wheel hashes, not a
new unconstrained resolution. Recreate and compare the lock byte-for-byte,
repeat the offline native resolution, and install only from that exact
wheelhouse into a temporary fixture with networking disabled.

Extend the same PR-only canary (25-minute ceiling, no scheduler or
provider secrets). Reuse the existing inventory/lock/distribution
functions in scripts/nli_runtime_import_probe.py, unchanged blob
4e4985b3740364a444a4d595f47ea98e71161da5. A separate read-only,
network-disabled nonroot container with bounded resources, no host
credentials and Python -I -S -B tests only the fixed version and --help
CLI commands; verify package origins and all 59 distribution versions.
Compare the complete installed tree before and after, and independently
check the bounded receipt. No authentication, runtime creation, user
code, private data, model execution or production runtime approval.
Use the existing pinned public dependency audit action from
python-quality.yml against the exact hash lock, no-deps, require-hashes
and strict; record its outcome separately even if the CLI fixture fails
after closure verification. No ignored findings or failure suppression.
An advisory scan is not complete supply-chain clearance. PyPI lists
the kernel-client 0.9.0 upload as not using Trusted Publishing; publisher
attestation, rights, and residual-risk acceptance remain open, independent
of the wheel hash or smoke results.

Actual isolated local Python 3.13.5: test-first missing-module RED
(exit 1, log SHA-256
6e6c96ea4f66ebf1dfc23d11697da052fccdce9066d94f331f88f0602a47ecd0).
Three focused receipt/lock/output methods then passed. After adding the
workflow boundary test, all four methods passed without skips, log
SHA-256 524e9a4bb7dd8473c4f42f94a680561d6e269332937cf15c5162b6c8e30085aa.
All six shell blocks passed bash -n. Exact shared helper reconstructed
byte-for-byte; new probe/test/workflow/lock blobs verified against the
locally tested bytes. No local Docker or actual package execution.
The existing static workflow test's timeout expectation changes from
20 to 25 minutes; fresh full hosted policy checks remain required.

An ancestry-preserving synchronisation receives central main
ccd7c9f6f047fef149dafc0636b41e2725298209 into the existing #397 draft,
retaining its previous head as first parent. Only three unrelated
privacy-review paths changed on main; retain all three. Other open
central PRs are disjoint. Preserve the original workflow/receipt
historical revision; this is a new hosted experiment, not reuse of the
old passing result. No change to the original optional preflight,
shared NLI helpers, rcagent #240 or #256–259. Independent review,
vulnerability dispositions, publisher/rights evidence, actual protected
receiving and the separate provider resource/credential/teardown
qualification remain open.


### Hosted failure and bounded diagnostic correction

Run [48235842022](https://github.com/edithatogo/repository-standards/actions/runs/48235842022)
at 6e6ef233d56ec8777845801455fbbe24e202db94 passed fixed public
binary acquisition, registry/hash comparison, offline native resolution
and installation of all 59 wheels. The separate informational CLI
probe exited 2; its original generic held receipt did not distinguish
the underlying failure. Do not infer a CLI compatibility defect, a
boundary defect or a successful smoke result from this observation.
The independent pip-audit 2.10.1 stage failed before advisory
collection because its Python 3.15.2 resolver selected a cp315 cffi
wheel against the already verified cp312-only hash lock. No vulnerability
result or package tampering established. Preserve both failures.

Reuse the exact previously verified lock, the same image and all
existing isolation controls. The audit adds --disable-pip to
--strict, retaining no-deps and require-hashes. The actual
pip-audit v2.10.1 requirement source supports this pre-resolved
mode: it checks pinned versions and hash presence without running a
second platform-inappropriate pip resolution. Native target-image
wheel acquisition, hash verification and offline resolution remain
prerequisites; the advisory lookup is not a second wheel-byte verifier.
Do not accept unknown or ignored advisories.

Add only fixed, allowlisted failure categories to the CLI probe and
a host-side verifier for held receipts. No raw package stdout/stderr,
exception messages, external commands, provider credentials or
additional authority. A probe failure still exits 2; diagnostics never
convert it to a pass. Local test-first RED missing diagnostic API
(exit 1; log SHA-256
310cc1e5a671748626741de46fe7f003726db7d6ffa7bdb7e4665ba6b99024ed).
Five focused methods GREEN, zero skips (log SHA-256
5558383e5c4d87b2e8170b63902dc63dd2b7453edea378c7d9f08ae33fcc7261);
all six shell blocks passed Bash syntax. Exact corrected local
probe/test/workflow blobs ae1b5f5b6e3fadb3ec393627d95070a4340e64a3,
f404c9d07644448998dad3c74bc19b2b6fec1f87 and
3db19a38783b2770bfd8e8792c604ebaed937a44 match remotely. No local
installation/import or full pinned suite executed; fresh hosted
validation and actual diagnostic/advisory outcomes required. Keep
the lock, original successful closure evidence, protected
receiving, independent review and live-provider holds unchanged.


### Namespace-origin correction and successful advisory lookup

Run [48236514735](https://github.com/edithatogo/repository-standards/actions/runs/48236514735)
again passed exact acquisition, registry/hash checks, offline resolution
and installation. The strict pre-resolved advisory audit passed. The
actual artifact 16251049460 (8,807 bytes; SHA-256
0080370752f75ec4ce63296a049d5fcf0afba9ed2ddff88923456fdd81eb2819)
was independently downloaded, all ZIP member CRCs passed and the
exact original lock digest matched. Its bounded CLI receipt reports
cli_origin_mismatch, with all authority flags false. The audit receipt
reports success, not publisher or residual-risk acceptance.

The official v0.8.1 source tree at
e8c602a92302388b72ee2af14549ece191826757 contains src/colab_cli/cli.py
(blob 27cceafefca0db7ad3a382aa4c53ef02f0d728cb) but no package
__init__.py. The former guard incorrectly required an origin file for
every package. Python namespace packages can legitimately have
spec.origin=None. Accept such a package only when its entire search
location list is the single expected, resolved directory inside the
already hash-bound installation. Regular packages must additionally
have a real origin file inside that same package directory. Refuse
missing specs, multiple paths, unowned directories or origin files.
No relaxation of the lock, inventory, isolation or receipt checks.

Actual local Python 3.13.5 test-first RED (missing origin helper,
exit 1, SHA-256
086b0c67153d482fb46aa4a3cb701d4380140d5fd0bb96c0b743bde24b10d31e),
then all six focused methods GREEN, no skips (log SHA-256
359dd309d9e97bc8bed2dc82ed15b9a1db7d1d2f1760dd94f1d3f191ff469555).
The new regression uses real PathFinder specs for regular and
namespace packages and rejects extra search paths, foreign origins
and absent specs. Exact tested probe/test blobs cccf595e3f1894563a4f9b1876b1175404e210de
and fdfa97496053fa1e1f916aec93b3cef35874dba7 matched remotely.
The existing workflow, audit flags and exact 59-wheel lock are
unchanged. Fresh hosted smoke and full policy checks remain required;
no provider admission, credential use, allocation or merge.
