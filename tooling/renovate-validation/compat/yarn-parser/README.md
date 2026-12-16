# Yarn parsing for the isolated Renovate validator

This private package supplies the three pure parsing functions used by the
reviewed Renovate 45.38.0 npm manager: `structUtils.parseDescriptor`,
`structUtils.parseRange` and `miscUtils.tryParseOptionalBoolean`. Its code is
adapted from the BSD-licensed Yarn 4.9.3 release identified in
[UPSTREAM.json](UPSTREAM.json), with the original [licence](LICENSE) retained.
It has no external runtime dependencies or installation scripts.

The override belongs only to this repository's isolated Renovate validation
installation. This package has its own name and version; it is not a Yarn
distribution and exposes no archive, filesystem, installation or workspace
operations. The real Renovate npm manager continues to execute its existing
Yarn lockfile and configuration parsing logic. Removing the unused package
manager implementation removes its vulnerable archive dependency from this
installation instead of installing a different tar API behind its callers.

`tests/test_renovate_yarn_parser.mjs` checks the installed dependency resolution,
the complete reviewed Renovate import surface and exact caller bytes. A changed
Renovate release or caller fails qualification until reviewed. The test also
executes the installed npm manager on Yarn lockfiles and zero-install settings,
and checks captured Yarn 4.9.3 parser results, including rejection behavior.
The functions retain descriptor hashes, range options and boolean semantics;
only the exported API surface is reduced.

After a frozen installation and the existing targeted RE2 rebuild, run from the
repository root:

```sh
NODE_PATH="$PWD/tooling/renovate-validation/node_modules" \
  node --test tests/test_renovate_yarn_parser.mjs tests/test_skill_update_managers.mjs
```

The [upstream removal proposal](https://github.com/renovatebot/renovate/pull/48874)
independently identifies the same three uses of Yarn core. It was still open at
review and is not represented as an upstream release or approval. This package
uses the existing BSD-licensed Yarn functions; it does not copy that proposal's
replacement code or tests. Remove this compatibility package when a supported
Renovate release no longer needs Yarn core, after repeating native qualification.
