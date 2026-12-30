# Qualified Renovate validation installation

This isolated npm installation runs the real Renovate configuration validator
and dependency-manager tests. Renovate remains the update provider. Its version
is pinned in `package.json`, and `npm ci --ignore-scripts` preserves the native
lock. Only the existing RE2 native build is explicitly enabled after install.

## Security repairs

The package overrides apply only inside this installation; they do not modify
the hosted Renovate service or packages installed in consumer repositories.

- Renovate and `cacache` 21.0.2 use glob 15.0.20 and minimatch 11.0.31. Native tests
  exercise Renovate's actual cache writes, expiry, removal and integrity scan,
  including a directory containing literal braces.
- Renovate 45.59.1 selects the maintained `tar` 8.1.12 dependency directly.
  Its metadata consumers now share `gcp-metadata` 9.3.0 and gaxios 8.4.0;
  the obsolete override for the retired metadata 8 path is removed. Both
  callers retain tested JSON-response/error contracts and no legacy rimraf path.
- The reviewed Renovate consumer uses only three pure functions from Yarn core.
  The [private parser replacement](compat/yarn-parser/README.md) retains those
  BSD-licensed functions, their original behavior and source attribution. It
  contains no archive or package-installation implementation. Its exact importer
  contract and 125 original-package observations are qualification inputs.
- The old log mover invokes rimraf only with `disableGlob: true`. The
  [literal deletion adapter](compat/literal-rimraf/README.md) preserves this
  callback contract using Node's native `fs.rm`, removing the legacy glob tree.
  Tests reject new consumers or changed caller bytes and exercise real
  cross-device fallback, literal paths, callback errors and symlink safety.

The two file dependencies have their actual private names in their own
manifests. The npm aliases and override references select them explicitly.
Neither adapter is a complete implementation of the upstream package it
replaces. Changes to the upstream import/caller contract must fail qualification
until independently reviewed. Retire the adapters when supported upstream
dependencies remove the affected paths.

## Reproduce qualification

Use Node 24.24.0, matching the `skill-updates` job in the Conductor workflow:

```sh
npm ci --prefix tooling/renovate-validation --ignore-scripts --no-audit --no-fund
npm rebuild re2 --prefix tooling/renovate-validation
tooling/renovate-validation/node_modules/.bin/renovate-config-validator --strict --no-global renovate.json
NODE_PATH="$PWD/tooling/renovate-validation/node_modules" node --test tests/test_skill_update_managers.mjs tests/test_tooling_dependency_compat.mjs tests/test_renovate_yarn_parser.mjs tests/test_renovate_dependency_security.mjs
npm audit --prefix tooling/renovate-validation --audit-level=low
```

The audit remains enabled for the complete installed graph. Adapter provenance
and behavior tests supplement the audit's package-name matching; a zero audit
count is not by itself a correctness or security review.

The [30 December 2026 maintenance qualification](../../conductor/tracks/skill_dependency_updates_20261216/renovate-maintenance-20261230.md)
binds the original hosted audit failure, official release/source identities,
native lock delta, unchanged adapter implementations and local results. Fresh
hosted checks, independent review and protected receiving qualify the candidate
separately from the historical track completion.
