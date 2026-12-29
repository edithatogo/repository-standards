# Enrolled frozen Python policy

The `python-security` profile can enforce a producer-owned catalogue for an
explicitly enrolled repository. The default remains advisory. This opt-in path
uses the existing 68 MIT Python rules and OpenGrep 1.33.1; it does not replace
the legacy registry gate or claim equivalent coverage. Workflow YAML, secrets,
PII, style and deeper CodeQL analysis retain their existing owners.

## Authority and enrollment

Use the composite from a **received, full immutable producer commit** and set
`enforce-admitted: 'true'`. The composite obtains the repository name and numeric
ID from GitHub's context. The producer checks both identities and the literal
source scope against `profiles/opengrep-frozen-admissions.json`. An unknown or
renamed repository, mismatched ID or wrong profile fails before scanning.
Changing a candidate's local catalogue cannot change a separately pinned
producer. The root's candidate qualification job and its received-producer
enforcement job therefore have different purposes.

The local CLI equivalent, run from the trusted producer checkout, is:

```sh
.venv/bin/python -I scripts/security_scanners.py \
  --profile python-security --root "$CONSUMER_ROOT" \
  --tools "$SECURITY_TOOLS" --output "$SECURITY_REPORTS" \
  --enforce-admitted --repository "$CONSUMER_REPOSITORY" \
  --repository-id "$CONSUMER_REPOSITORY_ID"
```

Local identity arguments are the operator's responsibility. A report, matching
hash or syntactically valid review URL cannot authenticate them or approve a
finding. There is no consumer-supplied catalogue path or automatic baseline
command. Catalogues are reviewed producer changes and take effect only when
the receiving consumer adopts their immutable producer revision.

## Finding-specific applicability

Each catalogue entry records one reviewed WARNING or ERROR observation, its
complete native finding SHA-256, exact source-file bytes, rule and severity,
specific rationale and actual review reference. The catalogue also binds the
engine, manifest, effective compatibility transform and original qualification
implementation. It never admits INFO findings or wildcard rule families.

Every current tracked Python file is scanned. A reviewed entry applies only
when the full native result, its source-file bytes and all declared context
still match. Relevant context can include Python callers or helpers, workflow
and container configuration, fixed input assets, and an explicitly bounded
tracked-file inventory where the rationale depends on the absence of additional
callers. An inventory uses a literal directory and either all files or Python
files; no glob exclusions are accepted. Its digest covers the sorted array of
exact `path` and SHA-256 pairs.

Context files must be regular stage-zero tracked files whose worktree bytes
equal the index. Their contents and the full observed index are checked again
after matching. Enforced target coverage must also equal the enrolled scope's
canonical stage-zero Python inventory, including for an empty-scope receipt;
every selected Python file must match its index bytes. Git reads disable lazy fetching, replacement objects,
filesystem-monitor callbacks and inherited Git configuration. They have bounded
output and share the five-minute scan deadline. Context reads are limited to
10,000 files, 8 MiB each and 256 MiB overall; catalogues are limited to 4 MiB and
10,000 entries. Missing or unreadable prerequisites fail execution.

An unchanged finding whose source or declared context changed is unresolved and
blocks. A new finding blocks. A fixed finding leaves its historical catalogue
entry inactive, so removing a problem does not require preserving the old
observation. Unrelated Python edits do not invalidate an entry unless its
reviewed rationale explicitly requires that broader inventory. Prerequisite
selection is part of independent source review; hashes alone do not prove that
the selected context is sufficient.

The whole-source version-two declaration in
[exact review evidence](opengrep-reviewed-findings.md) remains a separate
qualification interface. It binds the entire source and finding inventory and
never changes a gate. The daily admission contract does not relax that checker.

## Reports, gates and privacy

Enforcement emits common report version two. Every observed finding remains in
the normalized output with its original severity and count. Each row separately
states `reviewed_not_applicable_count`; the top-level `reviewed_count` is their
sum. The report includes the catalogue digest and inactive-entry count. INFO
remains visible and has zero admitted occurrences.

The gate passes only after complete execution with no unresolved WARNING or
ERROR occurrence. It returns `1` for unresolved findings and `2` for incomplete
execution or input/report failure. Version-one reports and default advisory
behavior are unchanged; a version-one `reviewed_count` cannot suppress a finding.

SARIF preserves every observation, stable fingerprints and severity. It adds
the admission counts as properties without suppressions or alert dismissal.
Publication remains an independent, disabled-by-default adoption decision;
aggregation is not proof of cross-engine deduplication. Normalized reports omit
native messages, snippets, individual native finding hashes, rationales and
review URLs. Aggregate-only output remains the default. No new secret, write
permission, external model API or paid scanning service is required.

The catalogue is source policy, not a public scan artifact. Admit public source
coordinates only after classification; do not publish private paths or native
material merely to enroll a private consumer. Its review URL records the source
of a decision and is never fetched by the offline evaluator.

## Receiving and maintenance

Receive the producer after independent implementation and finding review,
native qualification, complete policy checks and ordinary protected receiving.
Then qualify a real consumer using that exact producer commit before receiving
its opt-in caller. Record source inventories, all observed/admitted/unresolved
counts, error/skip counts, resource observations and the received revisions.
Keep existing gates and required-check identities intact.

The selected enrollment is limited to `edithatogo/repository-standards` and
`edithatogo/.github`. Root retains its local advisory candidate job and adds an
independent `Enrolled Python security` job using the received action. The pilot
opts its existing `Offline Python security` job into that same received action.
Both enrolled paths use aggregate-only artifacts and retain a strict exit-code
gate. Neither activates SARIF publication or changes other consumers' defaults.
Provider protection readback is required before calling either check
branch-required; workflow configuration alone does not establish that status.

When source, rules, engine or a prerequisite changes, retain the unresolved
result. Review the changed finding and its context before proposing an exact
catalogue update. Revert through the normal protected change path or restore
the last qualified producer pin; do not edit a result or weaken branch
protection to make an incomplete scan pass. Starter and estate-wide adoption
remain separate enrollment decisions.

The current receiving state belongs in the
[Conductor continuation](../conductor/tracks/security_stack_alignment_20261228/phase1-admitted-python-20261229.md).
