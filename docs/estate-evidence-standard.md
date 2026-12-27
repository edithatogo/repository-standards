# Evidence-grade estate inventory (F01)

The live evidence collector is `scripts/estate_evidence.py`. It is not a policy
writer or an enforcement certificate. A successful collection means the reported
credential-visible inventory was enumerated consistently; it does not mean all
repositories passed all controls.


## Current scheduled scope

The [public maintenance scope](public-maintenance-scope.md) is explicit.
The main-branch workflow passes `--public-owner-only`. The collector uses two
public owner listings and requires agreement with the owner ID and public
repository count. A `public_owned` receipt is complete only for that scope.
The older `public_only` fallback remains partial. Legacy mixed-scope receipts
retain their original meaning and expiry. Public receipts cannot authorize
the separate private lifecycle or remediation paths.

Registry rows outside the public list are ignored without resolving names.
For App runs, the workflow checks only public IDs also selected in the
verified installation token. Other public rows remain in the denominator
with unknown controls. An inventory mismatch, App error or failed publication
does not refresh the managed issue. Use the last verified aggregate with its
original timestamp and treat it as stale when it expires.


## Scope and identity

The scheduled inventory includes public forks, archives, disabled and empty
repositories. The legacy operator mode can also observe private repositories. Two paginated enumerations must agree on stable IDs and scope
metadata. This is an observation window, not an atomic GitHub database snapshot;
`generated_at` is the collection start and its conservative freshness origin. The collector detects duplicate/conflicting identities, missing totals,
partial API responses, repeated pages, page/request budgets and inventory drift.
The source records either explicit public discovery (`public_owned`) or a
legacy path (authenticated owner, installation or public fallback). A public
fallback is always partial. The
number of repositories invisible to the credential remains unknown, never zero.

The API client shares a rate-limit stop across capture workers. An observed
`429`, exhausted response budget, or explicit secondary-limit `403` stops later
request admission for that capture. Already admitted requests may finish, but
cannot clear the stop or retry afterward. A successful final response is retained;
unavailable subsequent observations remain unknown and partial page collections
remain incomplete. Ordinary permission-only `403` responses stay distinct.
Transient server errors retain their bounded retries unless the shared stop has
been set. There is no rate-limit retry sleep or automatic restart during the
capture. This follows [GitHub's rate-limit response guidance](https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api#exceeding-the-rate-limit)
without keeping the job idle until reset. The local 12,000-request ceiling is not
a guarantee that the credential's quota or secondary allowance is available.

The historical registry is reconciled by repository ID where available, then name
and same-origin alias resolution. Renames do not create a new identity; a recreated name cannot inherit a known
older repository ID or its exception policy; a 403 or
ambiguous 404 is unavailable, not proof of deletion. Newly registered and newly
created are separate quantities. No lifecycle or visibility setting is changed.

### Registry eligibility is narrower than audit discovery

The registry declares active, non-fork, non-archived, non-disabled repositories.
The full audit's `unregistered` count also includes observations outside that
definition. It must not be interpreted as a list of repositories ready to enroll.

New collections add the optional v1 `registry_scope` public extension, derived
inside the existing private collection from validated inventory metadata and
the reconciler's matched-ID map. It partitions each observed repository once:
disabled takes precedence over archived, then active fork, then active non-fork.
Each bucket separates registered/unregistered and current public/private
visibility. Counts also distinguish registry matches bound to a recorded stable
ID from matches currently resolved by name or alias. A missing stable ID is not
invented, and a recreated name cannot inherit a contradictory known ID.

The original inventory, unmatched, unavailable and control counts are retained.
The new cross-tabulation does not turn an unknown exception into a pass, change
registration, or grant repository-write authority. Complete/partial status is
carried from discovery; classifying partial observations cannot complete them.
Public and private validators reject unknown fields, invalid count types,
inconsistent partitions and disagreement with the original totals. Historical
v1 receipts without the extension remain readable, without an invented partition.
The classifier source is included in the receipt's input hashes and its aggregate
is bound into the drift digest.

The private snapshot also retains a minimal matched-ID/binding witness. Before
projection, the collector recomputes the cross-tabulation from those witnesses
and the captured repository metadata. Consistent totals alone cannot prove that
the eligible unmatched cells are correct. Missing, duplicate or unobserved
witness IDs and a partition inconsistent with them are rejected. These IDs and
their per-repository binding methods never enter the public aggregate.

Only aggregate counts enter the public JSON, Markdown and managed issue block.
Eligible public repositories can later receive a separately validated enrollment
proposal. Identifying proposals for new private repositories must remain in an
access-controlled operator store; neither public names nor per-repository hashes
or opaque substitute names are added by this classifier. Forks and inactive
repositories retain their observed disposition; ambiguous unavailable entries
remain unknown.

## Evidence semantics

Every private observation records state, assurance level, observation time,
source commit, run/check identity when available, evidence time and bounded
structured details. States are pass, fail, unknown, stale and not_applicable.
Configuration presence, execution evidence and enforcement are separate. This
collector never emits a successful enforcement claim.

The collector reads the default-branch head before and after collection. A
changed or unreadable head revokes current-commit claims. For public repositories
the collector combines classic required checks with the effective status rules
on that branch. If a permissions or absence response prevents a detailed
classic read, it checks the public branch summary at the same commit. This costs
at most two additional read endpoints per public repository within the existing
request budget. Rate limits still stop new requests. An incomplete summary, a
full or truncated page of effective rules, or conflicting classic check lists
leaves requirements unknown. The fallback grants no protection or enforcement
claim.

Keep every check returned by GitHub's latest filter, including simultaneous
suites with the same name and App. A successful check needs a completion time.
For legacy commit statuses use the latest update time per context, breaking
ties by status ID. A legacy status cannot prove App identity. Each required
name needs one result per specified App, or one result if the source is open.
Missing, extra or mismatched results prevent a pass. A fresh observed failure
takes precedence over unknown requirements. Pending, neutral, skipped and
cancelled results cannot establish success. These observations cover the
checks visible on the commit. Other merge conditions and downstream consumers
require separate evidence.

Schedule history first inspects each enumerated workflow's definition at the
captured default-branch commit. Three bounded, nonrecursive Git-tree reads must
establish the regular workflow file's mode and blob at that exact path; directory
witnesses and failures are cached by immutable commit within one repository.
Truncated, missing or ambiguous trees, symlinks and submodules remain unknown.
Directory entries are limited to 10,000 and source commits to 128 per repository.
The Contents API response must identify the same path, provide bounded inline
file bytes, and match the witnessed Git blob hash. The existing
hash-locked YAML parser reads those bytes as data; it does not execute a workflow.
Aliases, explicit tags, duplicate keys, excessive size/depth and malformed source
remain unknown. Missing, inaccessible or unsupported source is not proof that a
schedule is absent. An incomplete workflow enumeration also remains unknown.

A definition with no schedule is `not_applicable` and does not cause an otherwise
healthy scheduled-workflow aggregate to become unknown. A configured schedule
with no observed run is unknown. A configured schedule that GitHub reports as
disabled is fail. Only active scheduled workflows query execution history, on the
default branch, without filtering to completed or successful runs. The latest
run retains its own source commit and run ID; a queued, cancelled or failed latest
run cannot be replaced by an older success. If that commit differs from the
captured head, its workflow blob must equal the current definition's blob before
it can support current schedule health. A changed or unavailable old definition
is unknown. A moving default-branch head revokes schedule-configuration claims.

The bounded cron interpreter handles five UTC fields with numeric values, named
months/weekdays, lists, ranges and steps on ranges or `*`. It leaves simultaneous
restrictions on day-of-month and day-of-week, timezone extensions and other
unsupported forms unknown. Its search for the next opportunity is limited to
366 days. This is an execution-freshness observation, not a count of missed cron
invocations, a proof that each cron entry ran, or a guarantee about GitHub's
scheduler. It does not inspect whether an individual workflow's jobs performed a
useful mutation or were deliberately skipped.

A successful schedule observation expires at the earlier of eight days after
the run's creation and the next configured opportunity after that creation plus
a one-hour delay allowance. The allowance is this collector's explicit
observation policy, not a platform service guarantee. Recent completion or
rerunning an old run cannot reset the creation-time deadline. Hourly/daily
schedules therefore become stale well before the old blanket eight-day limit;
monthly evidence still ages out after eight days without claiming a missed run.
Current-CI run evidence retains its eight-day maximum age. Snapshot freshness is
at most 24 hours and is shortened at any passing schedule's deadline and when an
active policy exception reaches its expiry boundary. Revalidation recomputes the
schedule deadline; a new envelope cannot refresh old execution evidence.
The collector's daily schedule is unchanged. A passing hourly workflow can
therefore make the aggregate expire between daily audits. An expired receipt is
unavailable current evidence; it must not be presented as fresh until a new
collection succeeds. Increasing the full-estate collection frequency or adding a
lighter schedule monitor is a separate operational decision.
Exception dates are evaluated at observation time, not module import. Unregistered
exception policy is unknown, not an empty clean policy. Expired/invalid exceptions
are reported; no exception suppresses an observation.

### Evaluate an existing public receipt

`scripts/estate_evidence_freshness.py` validates the public schema and historical
envelope, then reports `fresh`, `expired` or `invalid` at an explicit UTC time.
The default is the actual current UTC time. Exact expiry is expired; invalid
future dates, inconsistent totals, extra private fields and malformed evidence
cannot become a fresh result. The evaluator performs no network requests,
collection, issue update or credential access.

```sh
python -I scripts/estate_evidence_freshness.py \
  --report estate-evidence.json --format markdown
```

Use `--now` for reproducible historical evaluation and `--output` for an
exclusively created result file. Exit codes are 0 for fresh, 1 for expired and 2
for invalid evidence or unavailable output. The evaluator preserves original
timestamps, run/source identity, partial-scope status and control counts. It adds
an evaluation time, not a replacement observation time. The publication job now
writes this view to its native Actions summary and stops before issue publication
if evidence has expired or is invalid. A successful age check establishes only
that receipt's original time window; it does not verify provenance, certify the
estate or create continuous monitoring between daily collections.

## Privacy, schemas and provenance

`schemas/estate-evidence.schema.json` describes private evidence.
`schemas/estate-evidence-public.schema.json` rejects identities, arbitrary
properties and raw API errors in public output. Both use draft-07. The isolated
validator wheel is hash-pinned in `tooling/estate-evidence-requirements.txt`;
consumer product dependencies are unaffected. Semantic validators additionally
reject duplicate IDs, stale/future envelopes, unsupported execution claims,
wrong-commit claims and inconsistent aggregate denominators.

Private output is an explicit mode-0600 exclusive-create file outside the public
output directory. It is never logged or uploaded by hosted CI, and is removed at
job exit. Operators needing durable private evidence can retain that file in an
access-controlled local evidence store. Hosted public artifacts retain only the
allowlisted aggregate JSON/Markdown and checksums for 90 days; no private
per-repository hashes or paths are published. A digest binds the full private
snapshot without exposing its rows. Source commit/run, interpreter and input
hashes identify the implementation and registry actually used. The aggregate
artifact receives GitHub provenance; a checksum alone is not an authenticity claim.

## Historical reconciliation

The July 2026 audit's 163-repository active/non-fork scope and November privacy
checkpoint's 303 total repositories have different denominators. The original
files remain untouched. Their timestamps, counts and input hashes are carried as
historical evidence, alongside current scope-aligned totals. No cross-scope
compliance trend or deployment percentage is inferred from them.

## Execution and publication

The scheduled Estate conformance workflow now runs the evidence collector, not a
static-registry-only report with detailed public uploads. Existing structural
policy scanner, impact simulation, remediation planner and bundle exporter remain
available for explicit private analysis; they are not silently presented as fresh
live-estate evidence. Managed remediation remains separately gated and plan-only.

The workflow pins its Python runtime. Credentialed collection runs only from main, never
from a pull request. It accepts the existing dedicated `ESTATE_AUDIT_TOKEN`. The initially proposed
automatic installation-wide App fallback was removed following the hosted
security review; no linter exception was introduced. A separately qualified
scoped App credential can be supplied through the same explicit token boundary.
The optional [renewable App setup](estate-audit-app-setup.md) now provides a
main-only wrapper with explicit App/installation identity, selected repository
IDs, fixed read permissions, issued-scope verification and token revocation.
It is selected only by `ESTATE_AUDIT_AUTH_MODE=app`; an App error never invokes
the existing token mode as a fallback. Live scope and F01 acceptance remain
separate gates.
Missing credentials fail closed; the repository-scoped default token is not used
as a substitute for estate access. No token value is printed or persisted.

The collector passes the SHA-256 of the public JSON through a job output
before attestation and upload. A separate publisher on central main uses
`attestations: read` and the [native verifier](../scripts/attested_evidence.py)
to check the downloaded bytes against that digest, the central repository,
`estate-conformance.yml`, main ref, event commit, run ID and attempt. Neither
a checksum from the download nor a run ID inside the report is trusted.
The publisher parses only the verified bytes and requires the report's source
and run to agree. The freshness summary still uses the original expiry.
Attestation identifies the producer, not the correctness of private observations,
the health of the estate or any remediation authority.

Only a fresh, schema-valid, complete public receipt can update one bounded
section of existing issue 16 (or the configured issue number). Verification
failure leaves the issue untouched. Expiry is rechecked after reading the
issue; the request budget permits at most one PATCH. The publisher creates no new
issues, preserves surrounding notes, rejects ambiguous markers and is idempotent
for an identical receipt. Live workflows are serialized. An existing bounded legacy generated section is replaced with the aggregate
section; owner notes outside generated sections are not rewritten.

## Verification and rollout

The ordinary unittest suite includes F01 pagination, scope, identity, freshness,
protection, exception, privacy and publication counterexamples. Full discovery
in the required `policy-gate` includes [schema acceptance](../tests/test_evidence_schema_acceptance.py):
private-field rejection, historical preservation and a complete synthetic pipeline.
On overlapping PRs, `validate-policy` keeps static checks and independently runs
that module on the same merge ref, not a second full suite. On push, schedule
and dispatch it runs full discovery before `reconcile-estate` can use credentials.
Schedule counterexamples cover PR-only workflows, disabled schedules, missing or
invalid source, symlink/tree/blob mismatches, changed definition bytes, delayed runs, stale successes and
deadline/envelope tampering. Source/blob identities, cron expressions and timing
details remain private; the public schema continues to expose state counts only.
Synthetic qualification is not live-estate acceptance. Close F01 only after the
source PR, hosted canary and authenticated inventory/publication evidence are
verified at their actual source revisions. No completion flag is inferred from a
queued job or a passing fixture suite.
