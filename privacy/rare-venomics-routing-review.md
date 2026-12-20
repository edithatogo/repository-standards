# Rare-venomics routing source-provenance review

## Scope and independently verified source

This bounded producer increment proposes one historical nonsecret finding
for rare-venomics PR #447. It preserves the scanner, installer, rules, exact
matching semantics, staged rejection and the 232 KiB registry limit.

The original consumer receipt is
[immutable source at line 62](https://github.com/edithatogo/rare-venomics/blob/c2740afb3f2f856f2084dc1cf34846ba551d22d3/research/qualification/repository-routing-2026-12-17/continuation-2026-12-20.json#L62).
Its complete Git blob is `eb80d8e722929018f2efeeb452863ecccc9f624e`,
3,968 bytes, with SHA-256
`58a0ad4211733ceae80cb613786f81732f71f7af736d053809630fbf5fe12395`.

The recorded revision names the official
[tokenizers 1.0 release commit](https://api.github.com/repos/huggingface/tokenizers/git/commits/e052d36970e84c51e8e7763688c0ef089f849b52).
Separate source review reconstructed its complete 1,875-byte signed Git commit
object and reproduced its Git identity. The object SHA-256 is
`d9f853e335ced62216fd2adbb2d37031799257a63feea1300790c6c74b6c0269`;
GitHub reported a valid signature. The exact receipt field equals that public
source revision. It records dependency provenance and has no authentication
role. Public visibility alone was not used to establish the disposition.

## Exact proposed historical identity

| Coordinate | Value |
| --- | --- |
| Consumer repository | `edithatogo/rare-venomics` |
| Original parent | `d4fe6e4128a62ed17a81fdd157de09fc3ddd1c4a` |
| Introducing commit | `c2740afb3f2f856f2084dc1cf34846ba551d22d3` |
| Path | `research/qualification/repository-routing-2026-12-17/continuation-2026-12-20.json` |
| Rule | `generic-api-key` |
| Starting line | 62 |
| Matched-value SHA-256 | `3123547237debc08ed35281678dfad2d81f33b79ca9ef2d5c8d7e047363dc482` |

The source-derived value digest and graph coordinates are independently
verified. Native recovery of the scanner's actual identity remains an acceptance
gate for this proposed entry. The canary must observe the real fields in memory
and delegate every classification to the unchanged production matcher.

All 307 records received at central
`934cb949ac47f5705c40336dd174c7ee5fc2cab9` remain identical and in order. Their
canonical JSON prefix has SHA-256
`bd1ba26142c14e10ea44186f22f7a404cf07b75b35e59db1c92d0debddaaac49`.
The candidate adds only the identity above: 308 records and 237,297 bytes,
within the unchanged 237,568-byte limit.

## Retained failure and current representation

[Consumer Strict run 50566485439](https://github.com/edithatogo/rare-venomics/actions/runs/50566485439)
retains the initial failures. Job 156028470253 detected two commit-range
occurrences; job 156028470420 detected one staged occurrence. Neither reviewed
a finding. The original durable commit and temporary merge
`4e05bda0155993890b08eb9e2f337722ad6aa07b` introduced the same line
in their respective diffs. No temporary-merge identity is proposed for admission.

Consumer `032919797fbcf60ac9f0af4f39c34adb90a427b5` clarifies the
current field as `upstream_source_revision` while retaining its complete value.
Independent comparison establishes that only the field name changed, both in
the intake and its copied review object. Original bytes remain at their
immutable source. This clarification cannot adjudicate historical matches.

[The next consumer scan](https://github.com/edithatogo/rare-venomics/actions/runs/50566997284/job/156030042079)
still detected exactly one historical finding and left it blocking. This is
the expected unresolved dependency, not an accepted or suppressed result.
Full current-source Strict and producer/consumer receiving remain separate
obligations.

## Required native qualification

The [bounded source canary](../.github/workflows/rare-venomics-routing-privacy-qualification.yml)
reuses the received CTW/Align pattern, checksum-verified Gitleaks and isolated
Git acquisition. It checks the exact detached original source, original parent,
complete ancestry and reviewed source blob without executing consumer code.

The original range must produce exactly one real scanner identity. With the
received base registry it must remain blocking; with the candidate registry it
must be the sole reviewed finding. Only predetermined aggregate receipts may
be emitted after all observed identities, source blobs and counts agree.

The historical temporary merge remains a negative control. Its own occurrence
must stay blocking even when the introducing commit is reviewed. Synthetic
controls also retain rejection of every changed identity coordinate, the same
value at another path, staged content and an extra unreviewed finding. Unknown,
missing or duplicate observations and failed counts must emit no raw values or
scanner identity details.

## Acceptance and receiving

- [x] Verify the independent public source role and original receipt bytes.
- [x] Preserve the 307-record prefix, exact matching and unchanged registry cap.
- [ ] Observe the actual original-range identity and base/candidate outcomes.
- [ ] Observe temporary-merge, staged, coordinate and extra-finding rejection.
- [ ] Complete independent source review and all applicable hosted policy,
  privacy, behavioral scanner, shared-action and provider checks.
- [ ] Receive the protected producer, then explicitly adopt its immutable pin
  in rare-venomics and verify current/staged/history and native-hook receiving.

No local project or scanner execution is claimed by this source preparation.
Producer CI must provide the actual qualification. Earlier failures, the
original consumer commit and prior central reviews remain intact.

The rollout remains open. This repair grants no model-quality, automatic-label,
scientific, publication, account-setting or credential authority.
