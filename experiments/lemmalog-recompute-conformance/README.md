# Lemmalog full recomputation: recursive source receipts rejected

## Decision

**Do not adopt the inspected full-recompute profile as a general recursive
source-receipt authority.** A fresh engine with all current source facts present,
followed by explicit `invalidate_derived()` and `run()`, still omits contributing
sources in two small graphs. Repeating full invalidation after the completed run
returns the same incomplete receipts. Correct Boolean reachability does not imply
complete source attribution.

This resolves the next proposed mitigation experiment without introducing an
engine into Sourceright, CiteLattice, rcagent or another consumer. It does not
change the [original 12-case experiment](../lemmalog-conformance/README.md), its
four failed assertions or its recorded outputs. Source validity, exact byte/span
checks, authorised views and domain judgments remain with their existing owners.

## Question and scope

The existing experiment demonstrated stale descendant receipts between update
epochs, and full invalidation repaired selected flat fixtures. Before building a
larger ledger/update adapter, this follow-up asks a necessary question: **does a
complete fresh rebuild produce complete source annotations when a recursive
relation has overlapping derivations?**

The source-receipt requirement is the existing `claim -> consumer` concern,
extended to the recursive graph-memory operation that would justify a relational
engine. The tested rules derive positive-length reachability from named directed
edges and then copy that relation into a consumer view. This is graph source
attribution, not textual support, semantic entailment, causality or source truth.
The currently received Sourceright revision evaluator is already a bounded
snapshot implementation; this experiment identifies no reason to replace it.

Each fixture supplies a complete external edge/source list. All confidence values
are fixed at one. Source labels such as `ad@1` are invented identities/revisions,
not authenticated source hashes. No temporal update, concurrent writer, neural
model or external dataset is involved. The largest fixture has five vertices and
five edges. There is no externally supplied rule program or input reader.

## Independent oracle

The oracle uses standard-library breadth-first traversal, separately from the
Datalog engine and its annotation operations. It first finds all positive-length
reachable pairs. For a reachable pair `(s,t)`, an edge `(u,v)` contributes exactly
when both of these hold:

- `s == u` or `s` can reach `u`.
- `v == t` or `v` can reach `t`.

The resulting finite union contains the sources of all directed walks connecting
the pair, including alternative paths and cycles, without enumerating infinitely
many walks. Finite recursive derivations can traverse a cycle; the oracle does
not invent a zero-length self-edge. Explicit hand-written chain/disconnected,
overlap and cycle expectations check the oracle independently of engine output.

## Decisive counterexample

```mermaid
flowchart LR
  a -->|"ad@1"| d
  a -->|"az@1"| z
  z -->|"zy@1"| y
  y -->|"yd@1"| d
  d -->|"de@1"| e
```

There are two paths from `a` to `e`: a short path through `d`, and a longer path
through `z`, `y` and `d`. Both paths are simple; this failure does not depend on
the interpretation of cyclic proofs.

| Consumer query | Required source set | Observed source set |
|---|---|---|
| `(a,d)` | `ad@1, az@1, zy@1, yd@1` | All four sources |
| `(a,e)` | `ad@1, de@1, az@1, zy@1, yd@1` | **Only `ad@1, de@1`** |

Renaming the two internal vertices from `z,y` to `b,c`, while keeping the same
topology and source labels, makes the corresponding fixture pass. Symbols are
interned in sorted order in both fixtures. This demonstrates a label/order
dependency in source attribution; the contract requires the same contributing
sources under that renaming.

The separate cycle fixture also loses sources: `(b,a)` omits `ab@1`, and `(b,d)`
omits `ab@1` and `ca@1`. Both fresh and repeated full-invalidation outputs have
the correct reachable-pair keys before the source-set assertion fails.

## Native result

Exact dependency: Lemmalog 0.2.0,
[`9cc2cf1bc050ddd67cc1c6b644953377b0b9ef9d`](https://github.com/JordyZomer/lemmalog/tree/9cc2cf1bc050ddd67cc1c6b644953377b0b9ef9d),
with `default-features = false` and neither MCP nor LLM features enabled.
The observed [feature tree](feature-tree.txt) contains only this test package and
Lemmalog; there is no additional compiled dependency.

Rust 1.100.1 on `x86_64-unknown-linux-gnu` compiled the final test package. The
locked, offline run returned **exit 101: four tests, two passed, two failed,
zero ignored**. The failing assertions are retained without expected-failure
markers or engine modifications. [conformance-output.txt](conformance-output.txt)
contains the actual full expected and observed source maps.

| Test | Result |
|---|---|
| Hand-checked chain and disconnected oracle/control | Pass |
| Equivalent, topologically named overlapping graph | Pass |
| Unequal-length overlapping paths with arbitrary labels | **Fail: incomplete receipt** |
| Recursive cycle with an outgoing edge | **Fail: incomplete receipt** |

Each fixture evaluates a fresh engine and then repeats full invalidation. The
fresh and repeated outputs agree. Formatting and all-target Clippy with warnings
denied pass. Compiler and command evidence are bound in [receipt.json](receipt.json).

The final Cargo output reports 0.25 seconds of build time and a rounded 0.00
seconds for the tiny test run. These are test/build diagnostics, not a workload
latency or memory benchmark. Comparative performance and a broader update/time/
concurrency profile were not pursued after this necessary correctness condition
failed.

## Interpretation and adoption boundary

The inspected evaluator explicitly describes fact novelty, rather than annotation
growth, as the delta boundary. Its
[`emit_head`](https://github.com/JordyZomer/lemmalog/blob/9cc2cf1bc050ddd67cc1c6b644953377b0b9ef9d/src/eval.rs)
merges annotations for an existing tuple without emitting another delta. Within
a recursive stratum, a later alternative can therefore enlarge an intermediate
receipt after a descendant has been processed. This is the causal interpretation
consistent with the two native failures, not a proof of every engine execution.

Full invalidation starts the same evaluation again, so it cannot by itself repair
this within-run defect. A consumer-owned source ledger remains necessary but
cannot make these engine receipts complete. Adding a second provenance evaluator
around the dependency would defeat the proposed simplification and is not done.

This result does not reject every nonrecursive or Boolean use of Lemmalog. It
rejects the tested pinned full-recompute profile for the broader recursive source
receipt contract. A future upstream change would require a new exact-revision
comparison that retains these assertions. No universal runtime, statistical,
clinical, security, deployment or engine-admission claim follows from this probe.

## Reproduction

Use Rust 1.100.1 from this directory:

```sh
cargo test --locked -- --test-threads=1
cargo tree --locked -e features
cargo fmt -- --check
cargo clippy --locked --all-targets -- -D warnings
```

After the pinned Git source is cached, the recorded test command is:

```sh
cargo test --locked --offline -- --test-threads=1
```

The test command should expose both source-attribution failures and return 101
for this exact revision. Keep the assertions failing and the rejection visible;
do not convert them into a passing ordinary CI claim. The experiment is isolated
from consumer/runtime manifests and the ordinary policy gate, like its predecessor.
Build output was directed outside the tracked experiment directory.
