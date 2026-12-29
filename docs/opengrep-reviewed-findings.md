# Exact review evidence for the frozen Python profile

The optional `--reviewed-findings` argument to
[`scripts/security_opengrep.py`](../scripts/security_opengrep.py) validates
finding-review evidence against a complete native scan. It returns the
original findings unchanged and adds a count-only `review_evidence` object to
the direct CLI receipt. It does not suppress findings, change severity, grant
approval, alter a gate, or replace the legacy registry workflow.

This is a qualification step for SEC-11. Default scans remain advisory; the
existing registry gate retains its own version-one disposition contract. This
interface leaves common JSON/SARIF reports, `reviewed_count`, artifacts and
publisher settings unchanged. The separate
[enrolled policy](opengrep-admitted-policy.md) consumes independently reviewed
decisions from an immutable producer and does not infer approval from this
evidence checker.

## Inputs and source binding

Run from the trusted producer checkout, with its qualified Python 3.15.1
environment and the previously verified Linux x86-64 OpenGrep executable:

```sh
.venv/bin/python -I scripts/security_opengrep.py \
  --root "$CONSUMER_ROOT" --source . \
  --engine "$SECURITY_TOOLS/opengrep" \
  --engine-sha256 46e8133cc490f9f50518061590ce2f6be5a08afaeda034471c0ceda4b3899808 \
  --manifest-sha256 a004b78f0f7cbe4594fdfeed85e6238e5fb3b405a9d7df4b71e42f2db0ea532b \
  --reviewed-findings .github/opengrep-frozen-review.json
```

The declaration path is relative to the consumer root. The declaration and
every selected Python file must be regular stage-zero tracked files, without
symlink components. Their current bytes must equal their Git-index bytes.
Source selection remains the complete tracked `.py`/`.pyi` inventory inside
`--source`; a declaration cannot narrow that selection. New source must be
staged before qualification. The command never changes the index.

The producer supplies the executable, original manifest, complete effective
compatibility-transform identity and configuration identity. Configuration
hashes the producer's `security_opengrep.py`, `security_opengrep_review.py` and
`opengrep/scan_qodana.py`. Consumer files with those names cannot replace the
producer modules or rule bundle. The source census is checked before/after
scanning and after review validation; selected index entries and declaration
bytes are also rechecked.

The source-file and aggregate budgets remain 8 MiB and 256 MiB, with at most
10,000 selected files. The declaration is limited to 4 MiB and 10,000 finding
entries. Git output is bounded; an index object's declared size is checked
before its bytes are read. Local Git reads disable lazy object fetching,
inherited Git configuration, replacement-object interpretation and
filesystem-monitor callbacks. Git must support `--no-lazy-fetch`; an unsupported
Git version fails the optional evidence action instead of silently allowing a
fetch. Review checking shares the scanner's deadline and does not fetch a review
URL or any input.

## Version-two declaration

Only these top-level fields are accepted:

| Field | Required value or binding |
| --- | --- |
| `schema_version` | Integer `2`; the legacy version-one document is insufficient for this frozen profile. |
| `engine` | Exactly `name`, `version`, `sha256`, supplied from the verified executable identity. |
| `rules` | Exactly `manifest_sha256` and `effective_sha256`; the latter includes the full qualified transform contract. |
| `producer_config_sha256` | SHA-256 of the producer configuration/implementation inventory described above. |
| `source_path` | Exactly the selected literal source directory, including `.` for the root. |
| `inventory_sha256` | The complete selected source inventory identity from the native adapter. |
| `files` | Sorted, complete array of exact `path` and `sha256` objects; no omitted, additional or duplicate file. |
| `review_scope` | Exactly `["WARNING", "ERROR"]`, fixed by the producer. |
| `finding_inventory_sha256` | Identity of the complete native finding inventory at all severities, including INFO. |
| `findings` | One exact declaration for every WARNING/ERROR native result, with no stale or INFO entry. |

Each finding entry contains exactly `path`, `finding_sha256`, `reason` and
`review_url`. The rationale must be nonempty and specific to that finding's
source context. A bounded GitHub pull-request or issue permalink with a
fragment records the review reference. Wildcards, duplicate keys, extra fields,
untracked declarations, unstaged changes, stale entries and incomplete native
execution fail validation.

The native finding identity preserves the legacy serialization exactly:

```python
hashlib.sha256(json.dumps(
    finding, sort_keys=True, separators=(",", ":"),
    ensure_ascii=False, allow_nan=False,
).encode("utf-8")).hexdigest()
```

The whole native result is included. Identical rule/path/line coordinates do
not preserve a disposition when native metadata, message, ranges or other
fields change. The all-severity inventory hashes the canonical JSON array of
sorted full-native finding hashes, using those same serialization settings.
Duplicate native identities fail. A changed INFO observation invalidates the
old inventory even though INFO has no individual disposition in this scope.

Do not require a declaration to contain the commit which includes that same
declaration: that would create a self-reference cycle. Exact source/index bytes
provide the binding; receiving records separately identify the reviewed commit.

## Evidence, approval and privacy

A matched receipt distinguishes native observations, in-scope findings,
matched declarations, undisposed findings and stale declarations. For example,
101 matched WARNING/ERROR entries with 53 INFO observations yields 154 native
findings, zero undisposed in-scope findings and 53 undisposed findings overall.
`all_findings_reviewed` is false in that case.

Every successful receipt states `approval_verified: false` and
`gate_effect: "none"`. A URL's syntax cannot establish reviewer independence
or authority. Existing independent source review, coverage admission and
protected receiving remain required. The checker never interprets an
`approved` flag, generates a baseline, prunes a stale entry or changes an alert.

The source census binds selected Python files, not every possible prerequisite
for a rationale. Workflow authorization, a container launch configuration or a
non-Python acquisition recipe must also be reviewed against the receiving
commit when relevant. The matching declaration alone does not admit those
assumptions or make this evidence mechanism sufficient for future suppression.

Review declarations can contain sensitive paths and native-derived hashes.
Keep them under the consumer's existing privacy and publication policy. The
printed receipt contains neither paths, native messages/snippets, individual
finding hashes, the finding-inventory hash, rationales nor review URLs. Temporary
native reports and diagnostics retain their existing deletion behavior.

With the argument omitted, direct scans preserve their existing behavior.
With it supplied, mismatch or incomplete execution returns the same fixed
error and exit `2`; a complete match returns exit `0` with the original advisory
finding count still visible. This is evidence validation, not a clean-source
verdict or admission of the frozen profile as a blocking replacement.
