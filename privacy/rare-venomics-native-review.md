# Rare-venomics native verification provenance

## Exact review boundary

This bounded review admits one historical occurrence in the original
[native verification receipt](https://github.com/edithatogo/rare-venomics/blob/9f834da083e66b1c52d44324e8724234b6301b47/research/qualification/envenomation-omics-intake-2026-12-18/native-hook-review-f4.json#L78).
Gitleaks 8.30.1 reported `generic-api-key` at line 78 of that exact file in
introducing commit `9f834da083e66b1c52d44324e8724234b6301b47`.
The registry binds the actual match's UTF-8 digest and all four coordinates.

Independent review reconstructed the complete signed, 1,329-byte public
[Git commit object](https://api.github.com/repos/edithatogo/rare-venomics/git/commits/516cdd3491df8c3b2f8af2266278f814fbe9c9ee)
from its immutable API fields and reproduced its Git identifier. The original
receipt uses that identifier to record the observed pull-request base during
native verification. This establishes source provenance without relying on
public visibility as evidence of safety. The field has no credential role.

The original 5,158-byte receipt reproduces Git blob
`ada02ef989069c38e977ff6f49dcd7df396bc090`. Its bytes remain in immutable
history. Independent directory and first-parent historical scans reproduced
the actual match; unredacted reports were kept in private temporary storage and
removed after safe identity projection. The historical replay used verified
partial Git objects and one exact path, so it is not a full-history audit.

The failed temporary pull-request merge also repeated the finding. It receives
no admission: each commit requires its own exact review and acceptance decision.
The consumer's current representation gives the field a neutral provenance
name. Historical detection remains active and requires this exact admission.

## Regression and receiving evidence

The dedicated regression first fails because the historical identity is absent.
Invented temporary receipts exercise actual Gitleaks detection, admission only
at the exact commit/path/rule/line/value identity, rejection after changing each
identity coordinate, continued staged rejection, and rejection of a repeated
finding in a different merge commit. A current provenance representation is
clean while the historical finding remains detectable. An additional unreviewed
credential pattern continues to block. Public fixtures contain no original
matched value or raw scanner report.

All 297 previously received secret-review entries remain exact. The candidate
contains 298 entries and occupies 228,807 bytes, within the unchanged 229,376-byte
bound. Scanner implementation, rules, schema, scope and staged behavior are
unchanged. The consumer's pin adoption and actual full receiving scan remain
separate gates after protected central publication.

The [coordinating track](../conductor/tracks/privacy_secrets_rollout_20261110/reviewed-findings.md)
records execution and reception. This review grants no scientific admission,
source rights, publication credentials or broader estate acceptance.
