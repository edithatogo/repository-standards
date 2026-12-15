# Workbench Dictate engineering archive review — 15 December 2026

Status: exact consumer source reviewed; central and final consumer receiving
checks remain required. This is a source-binding update only.

## Scope and ownership

The owner approved archiving the completed engineering work and carrying G2
unchanged into a linked deployment-acceptance track. Workbench PR 148 keeps the
Archive record in place, preserving its frozen input bytes and paths, and adds
`dictation_deployment_acceptance_20261215` under Workbench. The new track remains
blocked with verification not run. No device, representative documentation,
clinical-quality or release acceptance is inferred.

The reviewed consumer commit is `3d856d4b7581c20980d5ce8b221ae28c1dfd367f`,
tree `2fad50d94fb6ca9a65e942caeaf5547824c0fd76`, parent
`14ed7a47b0451655f6ff58fe456cb66fc62ffa14`. The locally scanned equivalent
`93f58f2155f927c8ddaee5216ed87c07c3028d5a` has exactly the same tree.
Only 20 documentation, planning and compact-evidence paths changed. Runtime
source, workflows, all reviewed sink files and historical execution receipts are
unchanged. The final consumer may change only its existing normalized policy SHA.

Central main was independently rechecked at
`a4622dbe7995f3762ef1573d931e2a77c554a96f`, tree
`13a5a940e3e21e5afd006838e002ca8f658b15e0`, received through PR 473 after
PR 472. Its selected runtime source `572a25d70d3cd8533caac0c2d0f6236a20f15829`
is its actual parent. Both earlier candidates passed 21 checks and both actual
image-control jobs; their received trees matched the qualified trees. The sole
other open central PR, 446, owns unrelated Go dependencies. The T6 integrator
owns this receipt refresh, note and track links; no other owner path is changed.

## Engineering evidence preserved at its executed source

The [ordinary hosted run](https://github.com/edithatogo/aegisworkbench/actions/runs/49501275272)
and [manual run](https://github.com/edithatogo/aegisworkbench/actions/runs/49502592222)
passed at `14ed7a47` with bundled Python 3.15.3. The manual Windows artifact
was independently downloaded and checked: ZIP SHA-256
`4fe7c49aaefa32a7d43868048740fb76e281123db64e18d0b48f9c7ffde44ae4`.
The actual child had a non-elevated medium-integrity, non-administrator token;
all nine qualifier and eight browser checks, staged write refusals and cleanup
passed. These observations retain their explicit DACL/import and hosted-runner
limits. The one-use dispatch workflow stays on a separate unmerged operator
branch and is not part of this consumer source. The frozen diagnostic was not
rerun; original failed attempts remain failures.

The [actual 14ed security job](https://github.com/edithatogo/aegisworkbench/actions/runs/49501276262/job/152392086303)
passed with exact source/rules/target binding, all 20 reviewed local findings,
zero blocking findings, eight image controls and both Archive labels. The full
14ed inventory is 43 successful checks and five scoped skips, none pending or
failed. The previous code-review summary remains attributed to `a2c953c`.
Independent reviewers verified the final closure evidence, all 29 new relative
links, original ledger/specification prefixes, the four frozen inputs and
verbatim G2. These are not executions of the later archival-closure revision.

The closure local Python 3.15.3 verification passed 170 root tests with one
existing skip in 34.316 seconds; Archive passed 405 tests with 15 skips, 19
station tests and 129 JavaScript tests. All 20 qualifier cases, the identifier
gate and whitespace check passed. The Archive health checker still reports
two unrelated stale tracks; no Dictate finding remains. No whole-repository
track-health pass is claimed.

## Fresh privacy binding

The unchanged pinned OpenGrep 2.0.0 strict scan ran on the clean closure tree in
2.829457 seconds: exit 1, zero scanner errors, 131 targets and the same 20
findings. Exit 1 represents findings retained for review. The complete report
is byte-identical to the prior scan, and every disposition is preserved verbatim.
Only `source_sha256` changes in `archive-local-flows.json`.

| Item | SHA-256 |
| --- | --- |
| OpenGrep executable | `37e93f4da5fd04a18c5c1febbdd12f7e98dfccd4d0c9cf2593bcb25eeb462da0` |
| Unchanged rules | `06e57369245d8895b85feabb8b936151c4233071edc81a5f9f47d193592636c0` |
| Unchanged checker | `3e7bdfd95947f5ab244fa8c9b3572142dd95499549a4d48d875e57d27580c9d4` |
| Reviewed closure source | `f94bfdc6d14fdd284139daa2991428c23f9ca44bcbc22f23a40e26b1916c4225` |
| Unchanged target set | `9d581d3d1e2f566ffe44017ace17e054a638665eae1a4986120b2cba09f1d63a` |
| Fresh private strict report | `7ee6f4f4d9a5bd28e69485b2d46c7b0e2786e2afa65c276349a27c9bc0acfe70` |
| Updated review receipt | `9b2c5e971a7fcc5e007fabab1f2d8813f45106a2938fc6a5c199c3d9c33a5b34` |
| Independent remote/tree review | `92fe28efe80c1fbfe4655f95fc4ce0a252733c5e1cbfe7907705d2857bbd0cb4` |

The unchanged checker returns `reviewed_local`, 20 reviewed findings and zero
blocking findings for this exact combination. Changing the source, rules or
target digest leaves all 20 findings blocking. The integrator independently
recomputed the clean source digest, replayed the fresh report and verified that
all receipt fields except the source digest remain identical. No normalizer,
coverage, rule, disposition, permission or test is weakened.

## Local central validation

The required command `PYTHONPATH=scripts .venv/bin/python -m unittest discover
-s tests -v` ran with bytecode disabled on the pinned Python 3.15.2. It completed
2,393 tests in 82.180 seconds: eight failures, 21 errors and 66 existing
capability skips. This is a failed local full-suite result, not a waived gate.
All 29 failing/error identifiers exactly match the preceding retained run:
the available 84,265,616-byte standalone executable exceeds the unchanged
64 MiB runtime-identity/preparation ceiling, and this executor refuses Unix
sockets with `EPERM`. No runtime-size bound, test or socket control was relaxed.
The new log SHA-256 is
`6bb24413159ba60eabea75c58c43c01398c550548de4b1bf81e7f05b049b5eb1`.

All five existing Archive SAST tests, the selected-track Conductor check and
`git diff --check` passed. Full hosted policy validation and both actual image
controls remain mandatory and will be verified at the exact candidate head.

## Required reception

Run the documented complete local policy command and retain its actual results.
Publish the central source and its descendant changing only the internal policy
SHA; require exact-head hosted policy checks and both actual image artifacts.
After squash reception, separately qualify the pin to the actual received source
so the permanent ancestry check passes. Then advance only the normalized
Workbench caller SHA and require that final consumer's actual security and
receiving checks. Verify the received trees; preserve all earlier source identities.

The broader vulnerability, image redistribution, application-adapter, isolated
runner, clinical deployment and release holds remain unchanged. This bounded
source review neither closes the central rollout nor the consumer's G2.
