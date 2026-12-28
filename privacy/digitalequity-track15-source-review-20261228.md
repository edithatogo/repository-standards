# Digital Equity Track 15 source-inventory review — 28 December 2026

Status: candidate exact review prepared locally on `privacy/digitalequity-track15-source-20261228`; independent review, protected producer reception, and consumer pin adoption remain required.

## Observed receiving failures

Both the weekly [Standards automation run 52186676091](https://github.com/edithatogo/digitalequity/actions/runs/52186676091/job/161376563711) and the manual [Standards automation run 52244484769](https://github.com/edithatogo/digitalequity/actions/runs/52244484769/job/161561282166) reported 44 Gitleaks `8.30.1` full-history detections (`40` already reviewed nonsecrets, `4` unreviewed `generic-api-key` findings) in `conductor/verification/maintenance-repair-20261220/track15-current-source.json` at lines `47`, `48`, `60`, and `99`.

A local replay with the unchanged checksum-verified Gitleaks `8.30.1` binary and `scripts/secrets_scan.py` against a complete multi-branch clone of `edithatogo/digitalequity` reproduced the exact same `44` detections (`40` reviewed, `4` blocking) across `621` commits. Two findings occur on `main` (and `feat/track25-joint-access-feasibility`) at PR #173 merge commit `d29d15d2bdbd594cd8de81b772d0e4568ff8fb6c`; the other two occur on remote branch `feat/track25-joint-access-feasibility` at commit `ad00cc0aac654913a3fb7a36098de4928f29a2eb`.

## Exact verified source roles

All four values are 64-character lowercase hexadecimal SHA-256 digests of committed project files in the same commits. Only the SHA-256 fingerprint of the matched value (`value_sha256`) is recorded below; raw matched values are omitted.

| Commit | Line | `value_sha256` | Referenced file | Bytes | Git blob | Matches Git bytes |
| --- | ---: | --- | --- | ---: | --- | --- |
| `d29d15d2bdbd594cd8de81b772d0e4568ff8fb6c` | 47 | `b7fb12f0ded609b4b49ae94530d146e2bb04c2edd4c1bb0e330f2d12191e5319` | `tools/access_routes.py` | 6,287 | `429a3b349ed99ca36cb08718dd63a6047dd8f4a2` | yes |
| `d29d15d2bdbd594cd8de81b772d0e4568ff8fb6c` | 48 | `e590ede1912b2142c4fa29c3b9fce4236a099eef6e790ca007317e8bf6f03085` | `tools/access_routes.sql` | 2,517 | `0996bc776a51ad3e4431e3cfcf45dfff1b3164c5` | yes |
| `ad00cc0aac654913a3fb7a36098de4928f29a2eb` | 60 | `fd3c09ed1dd7c361728c00f6dd99c406b9b8268179e0f1b14469f6b073a08259` | `tests/test_study02_access.py` | 8,300 | `28ea9505ab0e4d9933452c46c556f9da25f768c5` | yes |
| `ad00cc0aac654913a3fb7a36098de4928f29a2eb` | 99 | `b3afd64e2385e05d64a7499a4e2a286f77bc0428a4df1ab312a6bb6552c7ea5a` | `tools/study02_access.py` | 7,380 | `8af2a7499d7b426460c4c4330eaa275ebca0336b` | yes |

The inventory file blobs are `b2a5af48c3fd8b9a398155c97ad50f519aa7c0da` (at `d29d15d2`) and `76512f2cc475ebb822fac871db555d45732227cd` (at `ad00cc0a`). None of these four entries carries any authentication or credential role.

## Bounded change and verification

Appends exactly four `(commit, path, rule_id, line, value_sha256)` entries to `privacy/reviewed-findings.json` without modifying any of the `370` preceding entries (canonical SHA-256 `51b4849b9d4f2a1d0ced079871d8ad9a8144278b50745729720b5476d8d92b05`). Total registry size is `260,314` bytes under the unchanged `262,144`-byte (`256 KiB`) limit (`1,830` bytes headroom). No scanner rule, detector config, limit, or binary pin is modified.

Local `secrets_scan.scan(..., full_history=True)` with Gitleaks `8.30.1` against the full multi-branch clone returned exit `0`, `status: "reviewed_nonsecret"`, `detected_finding_count: 44`, `reviewed_nonsecret_count: 44`, `finding_count: 0`. The temporary raw Gitleaks reports were deleted immediately after verification.

This review does not address Presidio advisories/coverage gaps, `deny.toml` Rust licensing policy, repository ruleset bypass reconciliation, or any scientific, rights, CARE, or publication gate.
