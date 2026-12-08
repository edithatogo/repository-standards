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
