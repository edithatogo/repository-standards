# CI efficiency and observable results

Efficiency changes must preserve dependency integrity, caller isolation and the
existing checks. Measure an actual cohort before claiming a reduction in time or
resource use. Successful source tests do not establish hosted cache restoration,
image publication or support for another architecture.

## Fixed CI samples

Use the existing `scripts/ci_attempt_history.py` observer with `--runtime-sample`
and a JSON manifest. Each selected attempt supplies `run_id`, `run_attempt` and
`head_sha`. Optional `setup_steps` and `cache_steps` map workflow paths to exact
step names selected before extracting timings. Optional `cache_results` map
`job_id:step_number` to a result and SHA-256 of retained native evidence. The
observer checks identities and stable rereads; its input transport and supplied
cache receipts require independent provenance verification.

```sh
python scripts/ci_attempt_history.py \
  --repository edithatogo/repository-standards \
  --repository-id 1318044577 \
  --runtime-sample sample.json > runtime-report.json
```

The existing authenticated `gh` transport is read-only. An incomplete observation
exits 2 while retaining its report. Keep the manifest, original provider replies,
native logs and source revision beside the result. Include failed and cancelled
attempts; never replace their receipts with a successful rerun.

| Measure | Interpretation |
| --- | --- |
| Workflow update interval | Attempt origin to provider last update; not a verified completion timestamp |
| Dispatch to first runner | Attempt origin to first observed executing job |
| Job creation delay | Scheduling/dependency delay combined, without causal attribution |
| Job queue | Job creation to runner start; parallel waits overlap |
| Runner seconds/minutes | Sum of observed job occupancy, including failed and cancelled execution |
| Setup time | Explicitly selected setup steps; composite internals may be unavailable |
| Cache result | Native evidence only; absent observations remain unknown |
| Billable minutes | Unknown unless independently supplied by a billing source |

A cancelled attempt with no jobs does not prove zero runner use. Missing or
inconsistent timestamps remain unknown. Compare cold and warm runs only after
binding toolchain, dependency graph, machine class, source and executed checks.

## Readable job summaries

The shared `job-summary` action is immutable-pinned by its callers. It reads the
actual checked-out commit and reports named check outcomes, explicit reasons for
skipped/unrun checks, check counts, and separately supplied test counts. Missing
test counts are labelled as unavailable, never replaced with zero. Links bind to
artifacts in the same repository and run. Its matching JSON observation is kept
for 30 days with a run/attempt-specific name; callers include any matrix identity.

The reported job status is the status observed before summary generation.
Summary/upload failure still fails the job. A summary cannot certify its own
eventual job result or receiving acceptance. Generic `cache-hit` inputs retain
their raw provider values: setup-node, setup-python and actions/cache do not give
every output value the same meaning. Interpret exact hits using the relevant
producer source and retained native logs.

Executable test jobs remain read-only. Jobs that receive OIDC publication
authority process only declared report data in a fresh runner; summary helpers,
caller installation commands and restored executable caches stay out of them.

## Dependency caches and tool reuse

Keep lockfile-based npm/pip caches in their existing setup actions. Rust caches
must bind the operating system, architecture, actual compiler, Cargo lockfiles,
project/build configuration and exact coverage-tool version. Build outputs and
the coverage executable are reusable executable inputs, so avoid broad fallback
keys and save only from successful trusted default-branch runs. An isolated
coverage uploader receives the declared report artifact by its produced ID.
Cold/warm hosted receipts are required before claiming an observed benefit.

## Checkout scope

Use shallow checkout for jobs that inspect or build only the selected commit.
Request additional history only where a documented operation needs it, such as
ancestry validation, merge-base comparison or complete history scanning. Keep
credentials out of the checkout and retain immutable source selection. Submodule
checkout must follow the named tool dependency, rather than expanding unrelated
submodules as a side effect of a build.

The CodeQL scope job uses depth one for scheduled/manual all-language scans;
push, pull-request and merge-group comparisons retain full history. The eight
other full-history uses remain necessary for history scanning or receiving
ancestry checks. The local-agent target retains depth two to resolve and verify
the synthetic merge's second parent.

## Conditional container optimisation

A container profile becomes applicable when a named consumer has a Dockerfile,
a declared publication destination and a supported architecture set. Record
those facts before adding publication. Use Buildx with architecture-aware cache
scopes. Read-only jobs use `cache-from`; reserve `cache-to` for successful trusted
default-branch publication. Preserve cold-build verification and separate
untrusted build checks from trusted publication. Native smoke checks
and an inspected published manifest are required for each claimed platform.

An emulated build alone does not qualify a deployment architecture. Multiarch
publication must not be enabled for offline security images whose admitted
assets/runtimes remain architecture-specific. No consumer receives image push
authority merely by inheriting this efficiency guidance.

The examined `glkvm-8021x` consumer at
`daec04a1f37630da0934b3419c8b30fb9a3d162c` builds local testbed containers and has
no declared image publication destination or container architecture set. Its
[release verification boundary](https://github.com/edithatogo/glkvm-8021x/blob/daec04a1f37630da0934b3419c8b30fb9a3d162c/docs/RELEASE_VERIFICATION.md)
holds publication; native archive targets do not establish container platforms.
Cached multiarchitecture publication is therefore not applicable to that
observed consumer. A later testbed cache change remains a narrower consumer-owned
task. The central offline image qualification retains its explicit cold-build
and network-isolation contract.

See Docker's [cache backends for Actions](https://docs.docker.com/build/ci/github-actions/cache/)
and [multi-platform workflow guidance](https://docs.docker.com/build/ci/github-actions/multi-platform/).
