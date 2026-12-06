# Debian OpenSSL update candidate — 6 December 2026

The scanner base pinned at `e1656a553686e183aace10c40460263e883f27de` contains
Debian OpenSSL `3.5.9-1~deb13u1`. Debian identifies that version as vulnerable
and provides `3.5.10-1~deb13u1` in the [security update DSA-6682-1](https://security-tracker.debian.org/tracker/DSA-6682-1).
The three affected installed packages are `libssl3t64`, `openssl`, and
`openssl-provider-legacy`.

The 5 December `trixie-security` InRelease was verified with both Debian
archive signing keys in the pinned base image's keyring. Its SHA-256 is
`15053a31b739b69a7319abd0891e210e46f7e66a42075d110391d3dce4fe2414`;
the signed amd64 `Packages.xz` SHA-256 is
`bb9c0715a28d6e85ce607e1489b46f50e167185f10778f78a60a91a413ca97ca`.
Each replacement package's name, version, architecture, size and SHA-256 were
matched to that signed index. The three previously approved security packages
were also still present with unchanged hashes.

A local Apple Container diagnostic on Linux amd64 installed the three verified
packages without build networking, then copied the resulting complete runtime
filesystem into a fresh image. The package manager reported all three installed
at `3.5.10-1~deb13u1`, and Python 3.15.2, its OpenSSL binding and Git 2.56.1
started in a network-denied, read-only container. A Grype 0.121.3 all-layer scan
using a valid database built 5 December reported 239 matches in the original
rebuilt base and 200 in the diagnostic base, with no ignored matches. High
matches fell from 86 to 59; the 27 high OpenSSL package matches were absent.
These are advisory matches, not an exploitability determination. The diagnostic
image does not establish qualification of this committed recipe or of the full
scanner image.

The remaining 200 diagnostic-base matches require disposition and, where
appropriate, remediation. In particular, the latest source's generic SAST
path must not be treated as parity with a consumer's stricter tracked-source
scan without an exact compatibility check. Rebuild the full scanner from an
immutable policy, execute all existing image and consumer controls, collect an
all-layer SBOM and fresh advisory review, and qualify the actual runner and
consumer before repinning or merging a waiting consumer. No result here
authorises a security exception, release or runner registration.

## Exact source base and test limits

The updated source recipe built on Apple Container as Linux amd64. The exported
OCI index is `sha256:c0ce878730a06d388e34f3aac18967919f940391721705efc339de0bfebea912`;
its manifest is `sha256:8889d26aa8e4500d098cb12696b583f091d070c41ec2b530bb3607e20ac1fee7`.
The export's index, manifest, config and single runtime layer were checked by
hash and size. The installed package receipt matched preparation's catalog,
preparer, source, baseline and six-upgrade identities, with all three OpenSSL
packages at the intended version. Grype 0.121.3 scanned this actual base
across all layers: 200 matches, including 59 labelled High, with no ignored
matches and no High matches for the three upgraded OpenSSL packages. This
confirms neither the full scanner image nor the disposition of the remaining
advisories.

The 26 focused package-contract tests passed on Linux amd64. A broader run
of 1,640 policy tests under Rosetta reported three failures and 39 skips: a
0.2-second child-process case timed out, and two CI-interpreter-copy tests
could not use this container's copied shared-library Python in their isolated
probe. These results are retained, not replaced by the focused run. Hosted
policy and image checks on the eventual immutable source remain required.
