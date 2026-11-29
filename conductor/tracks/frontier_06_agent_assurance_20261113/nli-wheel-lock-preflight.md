# F06 historical NLI dependency-closure preflight

Refs #192, #196, #202 and #215. Separate preparation of candidate runtime
wheel evidence only, not inference, automatic promotion, installation, or
security acceptance. Retain existing independent review holds. No held branch
changes.

Historical exact-run artifact 15152675187, run 45892154154, 1357 bytes,
independently downloaded SHA-256
61f6fe4dfb55e50686c62eb67c21901cc5236dfdb4da39f295667291b583a9fd.
The 24-package pins file is the exact environment.txt member (Git blob
d4c658fc16bfb4a090f620336196574ed6030f3d). The previous receipt identifies
Python 3.12.16 Linux x86_64, ONNX Runtime 1.23.2 and no merge authority.
It does not identify wheel hashes or attest installed packages.

The hosted canary pulls the already tested #215 digest-pinned CPU image,
checks its exact config identity and platform, then uses binary-only
no-dependency acquisition of the exact public pins in an isolated
credential-free ephemeral container with network permitted only for acquisition.
No wheel is installed or imported. Verify downloaded names, versions, size and
SHA-256 against separately acquired HTTPS PyPI release JSON; refuse yanked
and unknown files. Generate candidate lock and public wheel manifest.
Resolve with native pip dry-run, --ignore-installed, --require-hashes,
--no-index, --only-binary and network none in the #215 bounded container
profile. Match pip JSON to every manifest file and digest. Retain aggregate
verification and candidate lock/manifest only; never upload wheel bytes or
private source. Bound collection by workflow/command timeouts and total
validated wheel bytes; download disk limits are those of the disposable
runner, not a production acquisition resource guarantee. Native cleanup
covers named containers on normal/trapped workflow exit, not runner loss.
PyPI release metadata is a separate consistency source, not independent
publisher attestation, licence/security approval, vulnerability clearance or
immutable historical wheel identity. This candidate resolution does not
qualify actual installation/imports or model inference.

Local missing-module RED then six passing focused methods on Python 3.13.5
and compileall. Source/test blobs df9d85dfdb4cb3c613b8d30285b8bf17ad712a14 and
7109868187269f08be7e6632cdf31a3bd30e8243. Native Docker and network unavailable
locally; actual hosted receipt and review required. Even if successful, a
separate review of the candidate lock and production runtime/asset provenance,
licensing, vulnerability, model and security acceptance remains necessary.

## Initial actual acquisition and frozen-lock correction

Initial head 9f2db9e259c7248b61519bd9276a9231dd6a1be4: [native run 46244885033](https://github.com/edithatogo/repository-standards/actions/runs/46244885033), artifact 15303602427 (3818 bytes), independently downloaded SHA-256 958614ff34f1b83ad098b4c332b28fa8e4a84063e80401acf711f21763bd63fc. All 24 actual wheels matched release metadata (51,060,010 bytes); offline resolver verified every local wheel/version/hash; no packages installed, no model executed. Candidate lock SHA-256 9bc0a016dacca3f375e4d0d75098213b85a1b4c69e953e50f2bb2f2eae6277eb, exact bytes now committed as tooling/nli-runtime-candidate.lock. Change acquisition to require the committed hashes; independently reconstruct lock from published metadata and require byte equality with the committed candidate. No automatically replaced lock or production admission. Seven focused tests and compilation passed locally after adding the static pins/lock equality check. This refresh preserves the original qualified artifact and reconciles concurrent non-overlapping catalogue merge #216. Fresh hosted qualification and review required.
