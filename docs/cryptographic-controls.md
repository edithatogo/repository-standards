# Cryptographic controls

This reference describes cryptographic purposes in the project-owned policy
tools, adapters and workflows. The source inventory was reviewed against
`ece689c342512afd7ab6bb92de06a99a2c073f65` on 16 December 2026; RSA key validation
and independent comparisons of local Git object bytes are added by the
accompanying change, rebased onto
`fa66ebd53c18d3272e21f7f3481c1dafac09d3d3`. Links identify the maintained implementation.
Upstream tools and consumer applications retain their own configuration and
qualification requirements.

The project calls Python, Node, OpenSSL and the GitHub CLI for cryptographic
operations. It does not implement a block cipher, signature primitive, key
exchange protocol or password hashing algorithm. Scanner rule text, deliberately
bad taint fixtures and synthetic test keys are not production security settings.
See [Interfaces and build evidence](delivered-interfaces-and-builds.md).

## Mechanisms and purposes

| Purpose | Implementation | Effective control |
| --- | --- | --- |
| GitHub App authentication | [Credential broker](../scripts/estate_audit_credential.py) | A supplied private RSA key is checked by OpenSSL, must have a modulus of at least 2,048 bits, and signs a short-lived RS256 JWT with explicit PKCS#1 v1.5 padding and SHA-256. |
| Receipt authentication | [Attested evidence](../scripts/attested_evidence.py), [signed ingestion](../scripts/inventory_signed_ingestion.py) | Exact SHA-256 bytes are checked against independently supplied context, then `gh attestation verify` binds the trusted repository, source, signer workflow and issuer. Artifact digest selection is fixed to SHA-256. |
| Evidence identity and change detection | [Private store](../scripts/inventory_private_store.py), [snapshot ledger](../scripts/inventory_snapshot_ledger.py), [Conductor cycle](../scripts/conductor_cycle.py) | SHA-256 identifies recorded bytes. The cycle also retains native Git object IDs. A local digest alone does not authenticate a producer or an independent rollback anchor. |
| Distribution and locked assets | [Asset verifier](../security/offline-ai/security/verify_assets.py), [model contract](../scripts/model_runtime_contract.py), [backport monitor](../tooling/npm-cli/audit_upstream_backport.py) | SHA-256 binds selected bytes and the reviewed manifest. The expected digest and source must come from the documented trusted route. |
| npm archive integrity | [npm probe](../scripts/merge_conflict_npm_probe.cjs) | SHA-256 identifies probe content; declared npm integrity is checked with SHA-512. |
| Yarn parser identity | [Compatibility parser](../tooling/renovate-validation/compat/yarn-parser/index.js) | Node SHA-512 preserves the upstream identifier contract. It is not a signature. |
| Python HTTPS clients | [App API](../scripts/estate_audit_credential.py), [GitHub adapter](../scripts/merge_conflict_github.py), [PR overlap client](../scripts/pr_overlap_check.py), [asset downloader](../scripts/nli_asset_snapshot.py) | Verified Python HTTPS provides certificate/hostname verification, TLS 1.2 or later, minimum key strengths and forward-secret cipher suites. Destination and redirect restrictions remain applicable. |
| Operational nonces | [Audit reports](../scripts/audit_community_bootstrap.py), [staging](../scripts/inventory_private_store.py), [transaction nonce](../scripts/merge_conflict_remote_transaction.py), [worker requests](../scripts/issue_lifecycle_worker.py) | Reviewed security-relevant nonce paths call `secrets.token_hex` or `uuid.uuid4`. Exclusive creation, ownership and scope checks also remain necessary. |

No project-owned production key generator was found. The App broker accepts an
existing service credential; it does not create an external-user password store.
The [DLP broker](../security/offline-ai/security/dlp_socket.py) uses a privately
owned Unix socket and implements no network key agreement.

## RSA key admission and signature compatibility

The App signer accepts a supplied unencrypted private key through its existing
configuration. It creates a private in-memory descriptor, delegates consistency
checking to `openssl rsa -check`, and reads only the public modulus to enforce
its actual bit length. A 2,047-bit modulus is rejected even though its encoded
byte count can equal that of a 2,048-bit modulus. There is no option to lower
the minimum.

The signing command fixes `rsa_padding_mode:pkcs1` so its output matches RS256.
EC keys and RSA-PSS keys cannot produce a token mislabelled as RS256. Malformed
or undersized keys, failed native validation and unsupported native output
produce the existing fixed `audit_app_signing_failed` error. The private
descriptor closes on every exit path. The key is not passed in a command
argument, inherited environment or persistent private-key file. Native output
is captured and excluded from user diagnostics. No GitHub request is made when
key admission fails.

Both PKCS#8 RSA keys and traditional PKCS#1 RSA private keys remain supported.
These choices follow the RS256 definition and minimum RSA size in
[RFC 7518, section 3.3](https://www.rfc-editor.org/rfc/rfc7518#section-3.3).
OpenSSL owns RSA parsing and mathematical validation; the wrapper does not
implement ASN.1 or RSA arithmetic. See the upstream
[`openssl rsa` options](https://docs.openssl.org/3.0/man1/openssl-rsa/) and
[`openssl dgst` options](https://docs.openssl.org/3.0/man1/openssl-dgst/).

The [credential tests](../tests/test_estate_audit_credential.py) exercise:

- successful verification of RSA-2048 PKCS#8 and RSA-3072 PKCS#1 signatures;
- rejection of RSA-1024, RSA-2047 and EC keys before the signing subprocess;
- refusal to issue RS256 using an RSA-PSS key;
- malformed-key failure and a CLI response containing only the fixed error,
  without a credential, OpenSSL diagnostic or API request.

These are generated local test keys. They do not access an existing App key or
qualify a live installation-token scope.

## TLS defaults and forward secrecy

Owned Python HTTP clients use `urllib` verified HTTPS behavior or an explicit
`ssl.create_default_context()`. Reviewed production source does not set
`CERT_NONE`, disable hostname checking, lower the TLS minimum or replace the
cipher list with a weaker one. Python documents TLS 1.2 as the minimum and,
since Python 3.10, forward-secret AES/ChaCha20 suites at security level 2, with
RSA/DH keys of at least 2,048 bits and ECC keys of at least 224 bits. See the
[Python SSL defaults](https://docs.python.org/3/library/ssl.html#ssl.SSLContext).

A local observation on Python 3.15.2 with OpenSSL 3.5.10 confirmed `TLSv1_2`,
security level 2, `CERT_REQUIRED`, hostname checking, and AES/ChaCha20 suites
with 128- or 256-bit symmetric strength. TLS 1.2 entries used ECDHE or DHE;
TLS 1.3 was also enabled. This inspects the configured client policy, not a
remote server connection or every consumer operating-system build.

The App JWT is a signature and does not establish a session key. Forward
secrecy concerns HTTPS key agreement. Delegated Git, package-manager and
GitHub CLI transports retain supported upstream implementations; this project
does not replace their cipher negotiation or add a weaker transport mode.
Several [scanner download workflows](../.github/workflows/reusable-opengrep-sast.yml)
also require HTTPS and at least TLS 1.2 explicitly.

## Native Git object IDs and SHA-1

Native Git object IDs identify a blob, tree or commit in the repository protocol.
Project tools reconstruct them to compare returned Git data, assemble a tree or
check a checkout. These comparisons can participate in a source trust decision,
so it would be inaccurate to label every SHA-1 call harmless merely because it
uses `usedforsecurity=False`. That flag is an API classification, not an
improvement to SHA-1 strength.

The distinction is the purpose and accompanying evidence:

| Reviewed sites | Role and accompanying boundary |
| --- | --- |
| [Action](../scripts/action_dependency_update.py), [Cargo](../scripts/cargo_dependency_update.py) and [pip](../scripts/pip_dependency_update.py) update helpers | Reproduce Git blob IDs for content records. Dependency integrity remains in the stronger lockfile digest and actual qualification. |
| [Conflict assembly](../scripts/merge_conflict_tree.py) and [verification](../scripts/merge_conflict_verify.py) | After writing each proposed blob, read back its bounded actual content and require exact equality to the proposed bytes before accepting the tree. Native IDs remain object locators and protocol consistency checks. |
| [GitHub queue adapter](../scripts/merge_conflict_github.py) | Fixed-origin, certificate-verified HTTPS authenticates the complete GitHub response, including returned tree/blob content. Native IDs check protocol consistency. The subsequently computed state SHA-256 is a state identity, not independent proof of origin; the trusted provider and scoped writer remain the authority. |
| [Conductor cycle](../scripts/conductor_cycle.py) | Streams actual committed blobs into SHA-256 and compares that independent digest with captured checkout files and symlink targets before execution. Snapshot SHA-1 values are retained as native identity metadata; admission uses the SHA-256 comparison. |
| [Private launcher](../scripts/merge_conflict_launch.py) and [workflow observer](../scripts/merge_conflict_watchdog_provider.py) | Native identity is checked alongside an independently supplied manifest or workflow SHA-256. The manifest does not authenticate the already executing launcher, interpreter or operating system. |
| [External-check harness](../scripts/merge_conflict_external_check.py), [probe](../scripts/merge_conflict_external_probe.py), [npm canary](../scripts/merge_conflict_npm_canary.py), [uv canary](../scripts/merge_conflict_uv_canary.py), [ref transaction canary](../scripts/merge_conflict_remote_transaction.py) | Construct or validate synthetic Git fixtures. Source/checker and payload digests have separate SHA-256 bindings where specified. These are bounded qualification tools. |
| [Document alignment](../scripts/document_alignment.py) and [anchor publication](../scripts/systemone_anchor_publication.py) | The advisory card comparator authenticates no source and grants no authority; independent release verification remains upstream. Synthetic anchor preparation requires an independently supplied checkpoint SHA-256, then its observation requires a SHA-256-bound plan and exact commit/checkpoint readback. Native IDs retain their protocol meaning. |
| [NLI preflight](../scripts/nli_asset_preflight.py), [candidate resolver](../security/offline-ai/provision/resolve_candidate.py), [Gitleaks candidate builder](../security/offline-ai/provision/gitleaks_candidate.py) | Reconcile upstream Git metadata during preparation. Large assets, binaries and reviewed manifests use SHA-256 separately; source selection still depends on the documented repository and provider. |

SHA-1 has a known collision weakness. Git's
[hash-transition documentation](https://git-scm.com/docs/hash-function-transition)
describes its content-addressing role and the move toward SHA-256. Current
native-ID contracts retain SHA-1 interoperability. This reference does not claim
that 160-bit IDs satisfy a 224-bit security-hash requirement or that TLS changes
SHA-1 collision resistance. New independent artifact integrity and authentication
mechanisms use SHA-256 or stronger. A Git object ID must not replace the expected
SHA-256 digest or signature verification in receipt, asset or private-installation
interfaces.

### Local Git content admission

A matching short Git object name alone does not establish that newly written or
checked-out bytes are the intended content. The local Conductor check therefore
reads the referenced committed blob, hashes its actual bytes and Git blob header
with SHA-256, and compares that digest with the separately captured checkout.
It applies the same strong comparison to symlink target bytes. Its streaming
reader retains the 128 MiB aggregate snapshot limit, including files larger than
the ordinary Git helper's 16 MiB captured-output limit, and uses one shared
30-second deadline per repository. One native read is used per tracked blob;
the deadline also bounds the cost of large file inventories. Size disagreement,
native failure or timeout
fails closed without exposing blob content or paths.

The two conflict assemblers already hold the exact proposed replacement bytes.
They now read the newly written blob through the existing bounded reader and
require byte-for-byte equality before incorporating it into an accepted
candidate tree. Their existing source-digest, tree, scope and downstream
verification requirements remain in force.

These checks preserve Git object IDs as locators while adding independent
content comparisons at the owned admission boundaries. They do not convert
SHA-1 into a stronger hash, migrate a repository's object format, or authenticate
an arbitrary Git database. The documented source-acquisition and repository
trust requirements still establish the provenance of that database.

## Other identifiers are not cryptographic keys or nonces

The [Cargo SBOM generator](../scripts/cargo_lock_sbom.py) uses UUIDv5 for a
reproducible `serialNumber` derived from the inventory name, source revision and
lockfile digest. The document separately retains the source revision and SHA-256
lockfile hash. Its deterministic serial is a label, not a signature, secret,
random nonce or independent integrity check.

The [hosted image qualifier](../security/offline-ai/provision/qualify_hosted.sh)
combines Bash `$RANDOM` with the process ID for a Docker registry container name.
The name is a start/stop/cleanup handle; unpredictability is not an authentication
control. The script marks the container as created only after successful
`docker run`, and the registry binds loopback. This classification does not
protect against another actor already authorized to control that Docker daemon.

Seeded `random.Random` fixtures and the Rust adapter's test-module timestamp
are synthetic test inputs. They do not generate production cryptographic
material. Secure-generator behavior comes from standard
[`secrets`](https://docs.python.org/3/library/secrets.html) and
[`uuid4`](https://docs.python.org/3/library/uuid.html#uuid.uuid4) implementations,
not the apparent unpredictability of an arbitrary name.

## Best Practices interpretation and acceptance evidence

The [official cryptography criteria](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.crypto_keylength)
separate minimum key lengths, broken algorithms, known serious weaknesses,
forward-secret key agreement and secure random generation. SHA-1 interoperability
belongs in the known-weakness explanation; it must not be hidden by claiming
every identifier is a strong security hash. Nor does SHA-1 alone establish use
of the separate criterion's example broken algorithms. The reviewed owned
security implementation contains no default use of MD4, MD5, single DES or RC4
as a security primitive.

Key admission supplies a concrete control for the supplied RSA key without
credential rotation or provider-permission changes. The digest and TLS rows
give actual defaults for other reviewed mechanisms. Badge answers must preserve
native-ID purpose and the known-weakness explanation. The dated application owns
the final answer and external submission; this reference does not itself claim
a passing badge.

The focused credential command is:

```sh
PYTHONPATH=scripts:tests .venv/bin/python -m unittest test_estate_audit_credential -v
```

All 25 credential tests passed on the candidate implementation with Python
3.15.2. New negative controls first failed on the preceding signer, then passed
with key validation and explicit signature padding. The complete policy suite
and hosted source receiving remain part of the integrating change's normal
validation, not additional cryptography criteria or permission to use a
different credential.

The three affected content-admission modules passed 153 tests on Python 3.15.2:

```sh
PYTHONPATH=scripts:tests .venv/bin/python -m unittest \
  test_conductor_cycle test_merge_conflict_tree test_merge_conflict_verify -q
```

Four new controls first failed on the previous implementation: misleading
short-hash claims for a regular file and a symlink, and different native blob
readback bytes in each assembler. All pass after independent content comparison.
The suite also verifies native SHA-256 repositories, symlinks, a file larger
than 16 MiB, short/extra/failed reads, an exhausted deadline and rejection of an
oversized committed object before its content is read. The six changed source
and test files pass the repository's Ruff checks. These results do not replace
the integrating change's complete policy gate and actual repository check.
