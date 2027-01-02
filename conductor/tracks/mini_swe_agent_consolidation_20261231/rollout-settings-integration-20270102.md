# LIB06 / LIB07 — existing rollout and settings integration

Owner instruction, 2 January 2027 (Australia/Brisbane): complete the existing
rollout and settings integrations. This increment continues AM-WP3 and AM-WP4;
it does not create another rollout controller or replace F02/F03 acceptance.

## Source and ownership

The implementation starts from received producer
`55da846222eedb2142f3a7ac6c3e2cc33cd69701`. LIB01, the bounded LIB02 canary,
LIB03's static runtime, and received LIB04/LIB05 are preserved. PyYAML remains
the workflow serializer. Renovate remains the dependency-update owner.

| Integration | Delivered behavior | Acceptance boundary |
| --- | --- | --- |
| LIB06 multi-gitter wrapper | Explicit public targets, bounded native traversal, collision preflight, per-target outcomes, independent repository/PR/head/tree observations and read-only receipt refresh | Native transport observations grant no receiving or rollback authority; unknown and partial results stay unsuccessful |
| LIB03 consumer assets | Separate consumer and immutable producer checkouts; native called-workflow identity; producer action/runtime/config/lock/registry delivery; policy/runtime comparison before run/publication | One received public consumer and its actual execution still require independent observation |
| Consumer interface | Exact caller/callee permissions and declared inputs/secrets; opt-in managed-file registration; allowlisted execution artifacts | Native consumer validation and correct repair/receiving are separate from process completion |
| LIB07 settings | Exact existing resource imports, live ruleset identity and strict checks, pinned native provider/CLI, native policy tests and scheduled read-only inspection | No live settings apply, durable backend, writer handoff or restore qualification is inferred |
| Estate intake repair | PR read permission plus numeric completeness diagnostics | Preserve rejection of incomplete inventories; fresh hosted evidence must test the permission hypothesis |

## Rollout observations

The wrapper continues to use multi-gitter for traversal and publication. It
reuses the existing GitHub client, pagination, identity predicates and bounded
subprocess cleanup. It records independently observed PR number, head, base,
tree, merge and rollback baseline. A successful native process does not conceal
per-repository failures. A missing response does not cause an automatic repeat
of writes. Receipt refresh remains read-only and keeps the bound candidate
identity through observation outages.

Native `--conflict-strategy skip` can still create a PR if another writer creates
the branch after preflight. Such an observation remains a branch conflict and
does not earn publication credit. Existing F03 reservation, protected receiving,
rollback and wave promotion remain authoritative. Interrupted wrapper execution
does not become a new resumable writer: the initial private incomplete receipt
and existing ownership/evidence path remain the recovery boundary.

The first consumer candidate is `edithatogo/physiology-medallion`, public numeric
repository `1517958168`. Its existing conflict observer, Python 3.12 environment,
hash-locked dependencies, native census/software checks, scientific readiness
register and concurrent FAIR/dependency work are preserved. The initial caller
qualification is a manual preview. No private/unfunded consumers or estate-wide
automatic writes are enabled by this source change.

## Settings ownership and import

The scaffold is bound to repository `1318044577` and existing main ruleset
`29688322` (`f02-default-branch-protection`). It preserves strict status checks
for `policy-gate`, `Analyze (actions)` and `Analyze (python)`, each bound to
GitHub Actions app `15368`, squash-only merging, zero required approvals and no
bypass actors. Release-tag ruleset `29690331` is outside this module's ownership.

OpenTofu `1.13.0` and GitHub provider `6.13.0` are pinned with the native signed
provider lockfile. The existing OpenTofu workflow validates the actual import
configuration, runs mocked policy tests against the same resources without
import blocks (a 1.13 compatibility requirement), and performs read-only live
inspection after received main changes, manual invocation and a weekly schedule.
Inspection uses disposable local state, imports only the fixed identities and
retains only an allowlisted summary. Native state, saved plans, credentials and
raw logs are not uploaded. Plan exit `2` remains drift and fails the job; access
failures remain unknown. No settings apply is invoked.

The durable backend identifier is not configured. Its locking, backup/restore,
exact-plan adoption and the handoff from `f02_apply_settings.py` therefore remain
commissioning gates. The F02 generic desired payload also requests two extra
checks and an administrator bypass; it is not the same as the received live
policy. An import-only no-change plan must not silently apply that different
payload or claim full F02 compliance. Permission-filtered security fields remain
unassessed in this inspection.

## Qualification and receiving

Behavioral tests cover per-target failure, collisions, ambiguous publication,
readback identity, observation outages, consumer/producer separation, preserved
publisher policy, receipt privacy and OpenTofu scope/drift handling. Generated
workflows must match all 39 pinned generation inputs. Native lint and the full
repository policy suite remain receiving gates.

Local signed-provider initialization passed. Provider-based validation and live
planning could not execute in the local environment because the provider's Unix
socket bind was denied before handshake. Hosted validation is required; that
local attempt produced no saved plan, imported state or provider API call.

Track metadata and the linked implementation PR record source qualification,
hosted checks, received producer identity and consumer observations separately.
AM-WP1's fresh bounded write cases, independent repair acceptance, dedicated App
commissioning and measured frontier comparisons remain open. No effectiveness,
code-reduction or estate-completion claim follows from these integrations alone.
