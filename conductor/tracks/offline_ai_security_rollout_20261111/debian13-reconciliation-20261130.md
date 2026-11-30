# Debian 13 image candidate reconciliation — 30 November 2026

Status: **original Debian 13 goal received through newer implementation; historical
compiler and OpenSSL experiments preserved but not activated.** This is a
current-base reconciliation record, not a release or vulnerability acceptance.

- Original [PR #159](https://github.com/edithatogo/repository-standards/pull/159)
  head: `993909a30fea9435672169817cf1fb279e84aa18` (preserved as first parent).
- Receiving main: `33849dab733aa5826ec64d0e52ef13e300c1d866`.
- Actual common ancestor: `4264e4056c3f7236e136edc05731d6017c28b09a`.
- Qualified policy source for the more recent image run: `1f59cdf290bf8ebeba40941dd4a573db278da858`.

## Decision

The historical PR described a Debian 13 slim runtime and an earlier package
closure. Current main already uses the newer pinned trixie Python 3.15.2 image
(`3c5426211a36454d7a58b31e306cfefaac2c63b016e9f1a067b652ec602a4d15`),
the accepted Node 24 bookworm-slim donor (only the binary and notice are copied),
and a separate trixie Git compiler image. Schema-3 os-packages.json binds
the exact base dpkg database, two runtime libraries, and signed upstream
Git 2.56.1. Git is built offline without its HTTP helpers. Replacing this
coherent set with the earlier schema-1 lock, old base digest, compiler profile,
and alternate Git package would invalidate that evidence. Preserve the newer
DLP source, review contracts, scanner settings, and #244's actual Gitleaks
rardecode 2.2.1 rebuild and lock hashes. Do not restore obsolete policy pins.

The older OpenSSL source/patch locks and compiler profiles are not independent
drop-in changes: the compiler lock explicitly binds the earlier Python image
and Git compiler catalog, and the old build installs a separate patched Debian
OpenSSL package set. They remain recoverable at the original head; do not
reactivate the old workflow or transplant patches onto a changed base.
The recorded Debian OpenSSL version alone does not establish whether each
backport is still needed or whether an upstream/vendor fix is already present.

## Evidence and limitations

The [later image job](https://github.com/edithatogo/repository-standards/actions/runs/46423294515/job/141863700568)
completed immutable policy selection, verified preparation and actual controls,
SPDX inventory, all-layer vulnerability evidence collection and evidence
retention. Artifact 15379329895, 16,655,236 bytes, metadata digest
`sha256:67f3d3a494249666946ceb042002e05ab9223471fda837692753070e4a967846`.
A complete recursive-tree comparison verifies all 111 runtime/privacy input
leaves (security/offline-ai, privacy, and scripts/build_privacy_wheels.py)
are byte-identical at the tested policy pin and receiving main. This does
not qualify a new full-policy commit, a different image, a registered runner,
or a consumer application. Artifact contents and residual findings have not
been independently reviewed here. No zero-vulnerability claim is made.

The [historical #159 image run](https://github.com/edithatogo/repository-standards/actions/runs/44786050741)
retains artifact 14654293737 (18,945,905 bytes, metadata digest
`sha256:aebbca77a36b35a154f88ea9aa40191ac02063c772bfeb7a2377537239a8f33d`).
Its PR reports 439 matches, 8 Critical, 152 High; those counts describe that
historical image only and are not the new image's results.

## Complete path-level disposition

The non-truncated three-way tree comparison contains 80 identical accepted
changes, 15 branch-only paths, 32 divergent paths, and 697 main-only changes.
The reconciliation preserves every receiving leaf. The only new proposed
file is this record. The historical first parent preserves all old source,
tests, patches, locks and evidence; deferring them from the current diff is
not silently accepting or deleting the experiments. No runtime or workflow
change is claimed.

| Path | Classification | Historical blob | Receiving blob | Disposition |
| --- | --- | --- | --- | --- |
| `.github/workflows/offline-image-qualification.yml` | divergent | `b731d7567992d84b9456909924793c4dac56b93e` | `20fa27b7a4669103b42f943b8480c699c8e3d9ec` | Keep newer image controls, policy identity, evidence collection and actual Git advisory checks. |
| `.github/workflows/offline-openssl35-backport.yml` | branch-only | `38df2e4b72678011951524d67dcd54a0b1b87561` | `absent` | Deferred historical experiment; retain original parent bytes, not active workflow or install inputs. |
| `.github/workflows/reusable-ai-sec-pipeline.yml` | divergent | `2cb09d294b55ae138538ec9b8ea9ce777385390c` | `99cda766cf9a1234ec8e45c7d1ddc8a0b9c2022f` | Keep newer image controls, policy identity, evidence collection and actual Git advisory checks. |
| `conductor/tracks/offline_ai_security_rollout_20261111/index.md` | divergent | `9c6d27e80b0ac2bbbcd2cb5dd209ba1db7fdbc0b` | `08f4276996acf12efbac310bac363def7de63d2a` | Keep newer receiving documentation or tests; old evidence remains historical. |
| `security/offline-ai/.opengrep/rules.yaml` | divergent | `dc40d4c1bf92a90b38910d82f3bc842af33c3068` | `9c76c807abbc0013f281b98deb69b84bace43910` | Keep receiving scanner/DLP implementation and its regression contracts. |
| `security/offline-ai/docker/qualify_image.py` | divergent | `837ab6bb36be09a2cefc425aa8669310b07806fd` | `e6cf327736ec43db6a1f5892280c3cf56325ed3f` | Keep newer image controls, policy identity, evidence collection and actual Git advisory checks. |
| `security/offline-ai/docker/README.md` | divergent | `5258e2eccf2bc56cf033bc3b3f50ae07810a4fc4` | `5e636f3a806af2e2803775a420a957fd4681b83f` | Keep newer receiving documentation or tests; old evidence remains historical. |
| `security/offline-ai/provision/base-images.json` | divergent | `c15ef409289927dfa07225884ed01db5bde6ca37` | `7ebd3d09ebf70b17a60e97baf46b4bf44655ae53` | Keep newer trixie base, signed upstream Git build and schema-3 package lock as one coherent contract. |
| `security/offline-ai/provision/Base.Dockerfile` | divergent | `b37d827a03abe0f91212b87e13470fc579d4d781` | `05addd983c09ca6dffd0cb87bfef73f78c07b2f5` | Keep newer trixie base, signed upstream Git build and schema-3 package lock as one coherent contract. |
| `security/offline-ai/provision/collect_vulnerabilities.py` | divergent | `aa09f48e5ac926224f3d7e57cc89d15203298d02` | `be291e6e6f7a7a68b4a161adc1158332d91d9440` | Keep newer image controls, policy identity, evidence collection and actual Git advisory checks. |
| `security/offline-ai/provision/git-compiler-packages.json` | branch-only | `bdbf510d30cb66d0fb03c0327f480537603ed86e` | `absent` | Deferred historical experiment; retain original parent bytes, not active workflow or install inputs. |
| `security/offline-ai/provision/gitleaks_candidate.py` | divergent | `d4198077966fde6b1881ce117d54990abae92b0e` | `6fa2eff197226bac76acacb6370169b419df73ee` | Keep receiving build and hash-bound catalogs; no rollback of #244. |
| `security/offline-ai/provision/gitleaks-build-sources.json` | divergent | `bfa417b387c30063a28a0369c0f442c29b3a979b` | `aa5c83c68d728bc89bfa3b5183737e8aa20c4ec9` | Keep receiving build and hash-bound catalogs; no rollback of #244. |
| `security/offline-ai/provision/gitleaks-reviewed/build.json` | divergent | `97e774e3a2798bb6b14dc2eb737e5256996ac045` | `b98f4bdd21dd10937119640a8e454077721f4cec` | Keep receiving build and hash-bound catalogs; no rollback of #244. |
| `security/offline-ai/provision/gitleaks-reviewed/go.mod` | divergent | `258b520491188ae196365108279a9ed65cf76806` | `3141c82ae87b677fa1751c5ecd65a0145e47fa17` | Keep receiving build and hash-bound catalogs; no rollback of #244. |
| `security/offline-ai/provision/gitleaks-reviewed/go.sum` | divergent | `5a6016785f35b89c91bceb5725367a771828984e` | `a56281d786f860598577b2b79bf555d861d3500f` | Keep receiving build and hash-bound catalogs; no rollback of #244. |
| `security/offline-ai/provision/openssl-compiler-packages.json` | branch-only | `5abdfe4eb227cc133fdc61216c6f2bcc36f990a9` | `absent` | Deferred historical experiment; retain original parent bytes, not active workflow or install inputs. |
| `security/offline-ai/provision/openssl-debian-patches/offline-CVE-2026-107493.patch` | branch-only | `10c72b98a9a5a0029e0727b51ed1486a3442bea3` | `absent` | Deferred historical experiment; retain original parent bytes, not active workflow or install inputs. |
| `security/offline-ai/provision/openssl-debian-patches/offline-CVE-2026-107496.patch` | branch-only | `29ec3d253eacb7aab3a3f2dd05fcb55dbf32f782` | `absent` | Deferred historical experiment; retain original parent bytes, not active workflow or install inputs. |
| `security/offline-ai/provision/openssl-debian-patches/offline-CVE-2026-124709.patch` | branch-only | `04150cea946dd487ac6bd54c8c1a88f0d706d658` | `absent` | Deferred historical experiment; retain original parent bytes, not active workflow or install inputs. |
| `security/offline-ai/provision/openssl-debian-patches/offline-CVE-2026-88823.patch` | branch-only | `9f2a42fb7e7c3e124d0da9efeceedb63871bd9dc` | `absent` | Deferred historical experiment; retain original parent bytes, not active workflow or install inputs. |
| `security/offline-ai/provision/openssl-debian-patches/offline-CVE-2026-95691.patch` | branch-only | `a27798df8e09e4e8d0eaaf805e4dab1e7bc37bbc` | `absent` | Deferred historical experiment; retain original parent bytes, not active workflow or install inputs. |
| `security/offline-ai/provision/openssl-debian-patches/offline-CVE-2026-95692.patch` | branch-only | `4acd6770ddaffd19e6e9f1b571461f75131c62d5` | `absent` | Deferred historical experiment; retain original parent bytes, not active workflow or install inputs. |
| `security/offline-ai/provision/openssl-debian-patches/series.lock` | branch-only | `5e9ec38223386d629bdd1595ba9251ca5ed6c002` | `absent` | Deferred historical experiment; retain original parent bytes, not active workflow or install inputs. |
| `security/offline-ai/provision/openssl-debian-sources.lock` | branch-only | `e743231add8a38ca761ad312768de41b806caa07` | `absent` | Deferred historical experiment; retain original parent bytes, not active workflow or install inputs. |
| `security/offline-ai/provision/openssl35-dane-guard.patch` | branch-only | `74cb7218b3bc0457106e32fd888dcd4a7344e9ca` | `absent` | Deferred historical experiment; retain original parent bytes, not active workflow or install inputs. |
| `security/offline-ai/provision/os-packages.json` | divergent | `549583034cadb836d5d2a47afb48f30265f3ccc7` | `5a29c19a9c391b706c58175700872c2e41994735` | Keep newer trixie base, signed upstream Git build and schema-3 package lock as one coherent contract. |
| `security/offline-ai/provision/prepare_git.sh` | branch-only | `d06fb9538e9de33711766df0226da322047bd421` | `absent` | Deferred historical experiment; retain original parent bytes, not active workflow or install inputs. |
| `security/offline-ai/provision/prepare_openssl.sh` | branch-only | `3972a0a03f5e61eb587b9d88b69ed4840f333009` | `absent` | Deferred historical experiment; retain original parent bytes, not active workflow or install inputs. |
| `security/offline-ai/provision/prepare_os_packages.py` | divergent | `f6f9fb91eb428163661bf0169d89d3272d1d6a61` | `fa93600fc5af9c0cf9fc3c8e1a54c082bea4c93d` | Keep newer trixie base, signed upstream Git build and schema-3 package lock as one coherent contract. |
| `security/offline-ai/provision/qualify_hosted.sh` | divergent | `cb2c30eb3fbadfe3ac2e12f339ab621159784fc5` | `094e68aeecb345a25a287c11abff333386a3b3df` | Keep newer trixie base, signed upstream Git build and schema-3 package lock as one coherent contract. |
| `security/offline-ai/provision/README.md` | divergent | `db5084516e7baa795d2d1cb358ef1796b95c3dce` | `fea4a3273d7e0c62eb7e163508ef991a0af4a33e` | Keep newer receiving documentation or tests; old evidence remains historical. |
| `security/offline-ai/provision/sources.json` | divergent | `cbc3b8405c029d9ee4ed60a958e80ed5872430f2` | `d756456a049c624264c486db50011a093be43759` | Keep receiving build and hash-bound catalogs; no rollback of #244. |
| `security/offline-ai/provision/test_openssl35_backport.sh` | branch-only | `d8966810a7b9837c6ca74f2a6e23a4093ea41d0a` | `absent` | Deferred historical experiment; retain original parent bytes, not active workflow or install inputs. |
| `security/offline-ai/README.md` | divergent | `13f8c39fbb0ac7c8aa97fa5e54292ce079b0ddff` | `f09978795f7f31b6ae18ff4e2593d08a7937bc90` | Keep newer receiving documentation or tests; old evidence remains historical. |
| `security/offline-ai/run.sh` | divergent | `b671b2655904995bb2d6ea7045ebaa8bee64bf72` | `ce0bea800cff8c9385899ac56f8d92dd9c1891e6` | Keep receiving scanner/DLP implementation and its regression contracts. |
| `security/offline-ai/scripts/verify_sast_fixtures.py` | divergent | `f48ba915c004e4dd98110dcee4fba0ebf3112261` | `2ee502edfa3c52334b0b0e76b783c2d3de61e2ab` | Keep receiving scanner/DLP implementation and its regression contracts. |
| `security/offline-ai/security/dlp_socket.py` | divergent | `aceb468b138f0ec1be66b7b37fa3c7cbc877d826` | `63f3f7e74b534b0a788c19c586524d696c1acfd4` | Keep receiving scanner/DLP implementation and its regression contracts. |
| `security/offline-ai/security/local_dlp.py` | divergent | `f82161881a93183c51c7c843e32701f49254cf0c` | `68c5a50ca57ee6a023ddd52dd4083221c284cab8` | Keep receiving scanner/DLP implementation and its regression contracts. |
| `security/offline-ai/security/quiet_exec.py` | divergent | `db9cc82bac97570b6d019f6eb6435364cfcf771a` | `558dab27c9bc62eae92b07d7a5d99c5a549dc035` | Keep receiving scanner/DLP implementation and its regression contracts. |
| `security/offline-ai/tests/test_dlp_socket.py` | divergent | `f0b01cb589b60467ccf7ac82e414396f9eb72189` | `cd7acf69b8ca4762c3aec13ea4fdd9a0fd2c0326` | Keep receiving scanner/DLP implementation and its regression contracts. |
| `security/offline-ai/tests/test_quiet_exec.py` | divergent | `0c4b082b145d696488b8edac97f44601a09fd940` | `e0f756acef248adda903ed7515728f25c9ee8502` | Keep receiving scanner/DLP implementation and its regression contracts. |
| `security/offline-ai/tests/test_verify_assets.py` | divergent | `38425c4618e4363bf5715cd781afc37fc2b1f6ac` | `8b967c030e58aeaf0320f936552c4493dba2d554` | Keep receiving scanner/DLP implementation and its regression contracts. |
| `tests/test_offline_gitleaks_candidate.py` | divergent | `213b75e21708d299402d58ec2ee2352b7f34f18c` | `5d764cf4b428b034d7181d650f7ebaef4d6973f2` | Keep receiving build and hash-bound catalogs; no rollback of #244. |
| `tests/test_offline_image_qualification.py` | divergent | `341b72eb9506efb2da24b2268e82a0d2e2275a42` | `4e571b72f0d7f83adc32121794355147dff37ea8` | Keep newer receiving documentation or tests; old evidence remains historical. |
| `tests/test_offline_os_packages.py` | divergent | `845d2cf55e04efbcca2c10fddc6757d42baa3108` | `2cb355a0b07846f1f676ed023d98c803a6c310de` | Keep newer receiving documentation or tests; old evidence remains historical. |
| `tests/test_offline_vulnerability_evidence.py` | divergent | `a1af9eb139540483fd4ced187dbf45894fd10593` | `d8a6d83ddfa56872b58dd1dec5b51b57d13c48a5` | Keep newer receiving documentation or tests; old evidence remains historical. |

## Remaining bounded qualification

1. Review the actual newer image inventory/advisory receipt and verify current
   vendor fix status and applicability, including OpenSSL and libcurl.
2. If a further fix remains necessary, prepare only that change against the
   accepted image and fresh exact base/closure. Preserve vendor signatures,
   licenses, immutable source and package identities, and negative controls.
   Prefer a verified vendor update over a custom backport where suitable.
3. Independently qualify any resulting native build, ordinary functional
   controls, network-denied scanner tests, exact image inventory and residual
   findings. Bind the immutable runtime policy source to the actual candidate
   without changing the source selector. Do not reuse old package or binary
   digests as evidence of new bytes.
4. The approved isolated host, application interception, consumer pin,
   vulnerability review, redistribution and release gates remain separate.

No image promoted, no scanner finding dismissed, no runner registered, no
protection changed and no merge to main performed by this reconciliation.
