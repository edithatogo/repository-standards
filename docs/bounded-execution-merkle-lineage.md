# Bounded Process-Group Execution, Two-Tier Merkle Lineage, and Deterministic Metamorphic Property Gates

Track: `bounded_execution_merkle_lineage_20261110` (`B01`–`B03`).
Machine-readable policy binding: [`profiles/scientific-native.json`](../profiles/scientific-native.json) (`bounded_execution_and_lineage`).
Lineage schema: [`schemas/two-tier-merkle-lineage-v1.schema.json`](../schemas/two-tier-merkle-lineage-v1.schema.json).

This standard codifies reusable engineering and scientific-integrity controls validated in `edithatogo/tobac` (`F00`, `H2`, PR #147 and PR #155) for scientific Python and Rust repositories across the estate.

## Claim boundary

Central policy definitions, JSON schemas, and estate-audit checks verify structural conformance and bounded synthetic byte-fixity/DAG checks only. They do **not** certify downstream consumer runtime execution, cross-repository byte-encoding parity, empirical calibrations, or scientific conclusions. Consumer repositories (`edithatogo/tobac`, `edithatogo/archive-govt-nz`, `edithatogo/voiage`, `edithatogo/innovate`, `edithatogo/kairos`) retain ownership of their own runtime, numerical, and lineage acceptance receipts.

---

## B01 — PGID-scoped bounded process-group execution (`run_bounded.py` / `bounded_process.py`)

Heavy test suites, calibrations, audits, and mutation runners on macOS and POSIX hosts must run under a bounded process-group wrapper conforming to the canonical `run_bounded.py` contract and reusing [`scripts/bounded_process.py`](../scripts/bounded_process.py) for bounded CLI subprocess capture and [`scripts/bounded_execution_conformance.py`](../scripts/bounded_execution_conformance.py) for read-only structural conformance checks.

### Mandatory contract

1. **Isolated session and process group (`start_new_session=True`)**:
   - Launch every bounded workload with `subprocess.Popen(..., start_new_session=True)` so the child becomes the leader of an isolated process group (`pgid = proc.pid`).
   - Do not inherit the caller's process group when enforcing termination or memory ceilings.
2. **Whole-group RSS sampling (`ps -o pid=,rss= -g <pgid>`)**:
   - Poll resident set size across the **entire process group** using `ps -o pid=,rss= -g <pgid>` and sum RSS across all returned PIDs (converting KiB to bytes).
   - **Single-PID polling is prohibited**: `ps -o rss= -p <pid>`, single-PID `/proc/<pid>/status` or `statm` reads, unaggregated `psutil.Process(pid).memory_info()` calls, and `resource.getrusage(...)` fail to capture memory allocated by worker children (`pytest -n`, `multiprocessing`, `joblib`, `cargo test`, or subprocess fan-out).
3. **Default workstation ceilings (single-developer macOS/POSIX research workstations)**:
   - **Memory ceiling**: `4 GiB` (`4,294,967,296` bytes) whole-group RSS.
   - **Wall-clock ceiling**: `40 minutes` (`2,400` seconds) measured via monotonic clock (`time.monotonic()`).
   - Explicit per-run overrides are permitted only when explicitly passed on the command line and recorded in the run diagnostic output; silent unbounded defaults are disallowed.
4. **Serial heavy-runner discipline**:
   - Execute heavy test, calibration, audit, and mutation workloads serially on single-developer workstations so concurrent heavy processes do not contend for unified memory or trigger swap thrashing and OS OOM kills.
5. **Streaming logs to disk**:
   - Stream child `stdout` and `stderr` directly to disk log files rather than buffering unbounded output in parent RAM.
   - For short trusted CLI queries that capture stdout in memory, reuse `scripts/bounded_process.py:run_bounded` with its hard in-flight byte bound (`MAX_OUTPUT = 16 MiB`) and monotonic deadline (`<= 120 s`).
6. **Fail-closed budget breach diagnostics**:
   - On RSS ceiling breach or wall-clock timeout, record deterministic failure diagnostics (fixed reason code such as `rss_budget_exceeded` or `wall_clock_timeout`, PGID, sampled whole-group RSS in bytes, elapsed monotonic seconds, active member PIDs, and log file path) and exit non-zero.
7. **Clean owned process-group termination without automatic retries**:
   - Terminate the entire owned process group via `os.killpg(pgid, signal.SIGTERM)` (or negative-PID `os.kill(-pgid, ...)`), wait through a bounded grace interval, escalate to `os.killpg(pgid, signal.SIGKILL)` if members remain, and reap the leader in a `finally` block.
   - Leader-only termination (`proc.kill()` without group termination) is non-conformant because it orphans grandchild workers.
   - **Zero automatic retries**: never silently retry a workload after a budget breach or non-zero exit.

### Structural conformance and resource-receipt boundary

- `scripts/bounded_execution_conformance.py:assess_pgid_runner_conformance(source)` performs a read-only AST inspection (zero code execution, inspecting subprocess command arguments and resolved local/module command variables rather than arbitrary diagnostic or log string literals) verifying `start_new_session=True`, PGID-scoped `ps -o pid=,rss= -g <pgid>` sampling, process-group termination, and absence of single-PID RSS polling. It always emits `runtime_verified: false`.
- Per [`docs/scientific-native.md`](scientific-native.md) and `scripts/scientific_ecosystem.py`, local workstation PGID-scoped enforcement is **not** relabelled as `descendant-rss` or `cgroup-peak` resource-receipt proof. Any descendant that calls `setsid()` to leave the owned PGID is a documented limitation of PGID-scoped sampling.

---

## B02 — Two-tier Merkle scientific lineage attestation

Scientific provenance sidecars must never create self-referential hash cycles when audited by downstream consumers. The B02 standard separates executable code identity from immutable data/extract evidence into two disjoint tiers validated against [`schemas/two-tier-merkle-lineage-v1.schema.json`](../schemas/two-tier-merkle-lineage-v1.schema.json) and [`scripts/lineage_manifest.py`](../scripts/lineage_manifest.py).

### Two-tier architecture

| Tier | Manifest Field | Covered Inventory | Canonical Digest Construction (`sha256-merkle-candidate-v1`) |
| --- | --- | --- | --- |
| Tier 1 (Runner / Code Closure) | `runner_closure_sha256` | `runner_files`: executable scripts, lockfiles, and schemas (`{path, sha256}`) | `SHA256(b"closure\0" + canonical_json(sorted([path, sha256])))` |
| Tier 2 (Evidence / Data Registry) | `evidence_registry_merkle_root` | `artifacts`: immutable raw inputs and generated outputs (`{artifact_id, raw_path, extract_path, raw_bytes_sha256, extract_sha256, depends_on}`) | Binary SHA-256 Merkle root over sorted `[artifact_id, raw_bytes_sha256, extract_sha256]` triples; leaf = `SHA256(b"leaf\0" + canonical_json(triple))`; node = `SHA256(b"node\0" + left_bytes + right_bytes)` with odd-tail promotion |

Canonical JSON serialization uses UTF-8 encoding, sorted object keys (`sort_keys=True`), compact separators (`(",", ":")`), no duplicate keys, and no non-finite numbers (`allow_nan=False`).

### Mandatory integrity invariants

1. **Strict tier disjointness and portable path normalization**:
   - All `runner_files[*].path`, `artifacts[*].raw_path`, and `artifacts[*].extract_path` entries must be portable relative paths with zero duplicates, zero case-folded collisions, zero parent/file prefix collisions, and zero cross-tier overlaps.
2. **No self-referential hash cycles**:
   - The manifest payload itself must never appear as a staged object in either tier (`objects[path] != raw`).
   - Declared `depends_on` edges over `artifact_id` must reference known manifest artifacts and form a strict DAG; self-loops (`a -> a`), mutual cycles (`a -> b -> a`), and transitive cycles are rejected fail-closed (`cyclic_dependency`).
3. **Independent raw-manifest digest binding**:
   - Because `evidence_registry_merkle_root` commits to `(artifact_id, raw_bytes_sha256, extract_sha256)` triples, callers must verify an independent SHA-256 digest of the raw manifest bytes (`expected_digest`) so `raw_path`, `extract_path`, and `depends_on` metadata cannot be substituted without detection.
4. **Bounded staged-byte verification**:
   - `scripts/lineage_manifest.py` enforces explicit bounds (`<= 256` rows per tier, `<= 1 MiB` manifest JSON, `<= 32 MiB` total staged bytes) with zero raw filesystem reads or directory traversal.

### Consumer alignment and candidate algorithm boundary

Read-only reconciliation with `edithatogo/tobac` (`scripts/hosted_lineage.py` at commit `fe06ef5958ba0f218317a738fe8de95973300a12`) and `edithatogo/archive-govt-nz` (`tobac_merkle_lineage_provenance_20261110` at commit `a17b5cf537f06fcd5bce977854da40e51a059c81`) confirmed the two-tier separation objective and sorted `(artifact_id, raw_bytes_sha256, extract_sha256)` leaf structure (see [`two-tier-lineage-candidate.md`](../conductor/tracks/bounded_execution_merkle_lineage_20261110/two-tier-lineage-candidate.md)).

The schema intentionally pins `algorithm: "sha256-merkle-candidate-v1"` rather than claiming qualified cross-repository byte-encoding parity. `scripts/lineage_manifest.py:inspect_manifest` returns `provenance_verified: false`, `scientific_qualification: false`, and `write_authorized: false`. Consumer encoding parity, original-to-extract coordinate verification, cryptographic signatures, and hosted consumer qualification remain separate downstream gates.

---

## B03 — Deterministic scientific metamorphic property testing gate

Scientific numerical kernels must pair analytical reference oracles (closed-form solutions, exact small-dimension expectations, and known boundary cases) with deterministic metamorphic property-based test suites.

### Determinism and execution rules

- **Python (`Hypothesis`)**: Decorate scientific property tests with `@settings(derandomize=True, deadline=None)` so example generation is reproducible across workstations and CI while disabling flaky wall-clock heuristics without weakening explicit outer hang bounds (`B01`).
- **Rust (`proptest`)**: Pin deterministic RNG seeds / fixed `ProptestConfig` parameters and check in `proptest-regressions` seed files for every reproduced failure.
- **No silent retries**: Never mask failing property counterexamples with retries or label timing heuristics as numerical defects (consistent with [`docs/scientific-native.md`](scientific-native.md)).

### Required metamorphic invariant families

1. **Semigroup subdivision (`semigroup-subdivision`)**:
   - For Markov and competing-risks transition operators $P(\Delta t)$, subdividing any time horizon satisfies the Chapman–Kolmogorov composition relation $P(t_1 + t_2) = P(t_1) P(t_2)$ within declared numerical tolerance, with $P(0) = I$.
2. **Mass and cohort conservation (`mass-cohort-conservation`)**:
   - Total probability mass or cohort headcount across transient and absorbing states is invariant across all time steps ($\sum_s p_s(t) = 1$, $\sum_s N_s(t) = N_0$) and every state occupancy remains non-negative under valid transition rates and inflows.
3. **Dominance and partial-identification interval monotonicity (`dominance-partial-identification-interval-monotonicity`)**:
   - Adding identifying restrictions or nesting feasible parameter sets monotonically narrows (never widens) partial-identification bounds ($[L_{\text{tight}}, U_{\text{tight}}] \subseteq [L_{\text{wide}}, U_{\text{wide}}]$), and statewise payoff dominance preserves optimal decision ordering.
4. **Blackwell garbling non-negativity (`blackwell-garbling-non-negativity`)**:
   - Under conventional single-decision-maker Value of Information assumptions (costless, ignorable information with conditional expectation computed before decision maximization), applying any row-stochastic garbling channel $G$ to a signal weakly reduces expected value of sample information ($0 \le \mathrm{EVSI}(G \circ Y) \le \mathrm{EVSI}(Y) \le \mathrm{EVPI}$).
   - Consistent with [`docs/scientific-result-contracts.md`](scientific-result-contracts.md), strategic multi-player information values may be negative and must never be zero-clipped or relabelled as conventional EVPI/EVSI.

### Reference consumers

| Repository | Primary B03 Scope | Reference Artifact |
| --- | --- | --- |
| `edithatogo/tobac` | Competing-risks semigroup subdivision, cohort conservation, partial-identification monotonicity under `@settings(derandomize=True, deadline=None)` | `tests/engineering/test_properties.py` |
| `edithatogo/voiage` | Blackwell garbling non-negativity, EVPI/EVSI monotonicity, signed strategic information value separation | Consumer-owned qualification receipts |
| `edithatogo/innovate` | Diffusion/adoption cohort conservation, parameter monotonicity, Rust/Polars metamorphic invariants | Consumer-owned qualification receipts |
| `edithatogo/kairos` | Discrete-event/ABM replay determinism, resource/state conservation, deterministic `proptest` seeds | Consumer-owned qualification receipts |

---

## Central verification commands

```sh
PYTHONPATH=scripts:tests python -W error -m unittest \
  tests/test_bounded_process.py \
  tests/test_lineage_manifest.py \
  tests/test_bounded_execution_standard.py \
  tests/test_scientific_ecosystem.py \
  tests/test_innovation_scope_policy.py \
  tests/test_policy_control_plane.py \
  tests/test_evidence_schema_acceptance.py
python scripts/scientific_ecosystem.py policy profiles/scientific-native.json
```
