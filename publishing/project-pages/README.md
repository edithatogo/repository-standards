# Academic project page reference

This package keeps the useful local overlay and qualifications from
`edithatogo/Academic-project-page-template` at
`21882b8089b83cf933808143b8b2e07a0ca911bf`. It references the maintained
[upstream project](https://github.com/eliahuhorwitz/Academic-project-page-template)
without copying its stock media, fonts, HTML and CSS.

The common upstream base is `db5604084c8f0c585a8f0c5cf772a9bd7563e46f`.
The observed upstream head is `d38af1ccae1ce82c3404d2820c4c646afd409f81`;
it has later HTML, CSS and JavaScript changes. The overlay is qualified against
the common base. Applying it to a newer upstream revision requires reviewing
that revision's entrypoint changes and testing the resulting page in a browser.

## Retained work

`source-delta.patch` preserves all ten donor changes. `overlay/` carries nine of
those files, with the obsolete Dependabot configuration removed because central
Renovate owns receiving updates: its own JavaScript
entrypoint change, ESLint configuration, pinned pre-commit hooks, contribution
and citation metadata, PR template, privacy and conflict-observer configuration,
and the remaining configuration. These historical workflow/provider files
are inert inside this reference package. The receiving repository's root
workflows and Renovate configuration govern this package.

`source-delta.patch` records the complete donor diff against the common upstream
base; `source-manifest.json` records every original source blob. The full original
source commit remains the historical reference. No upstream stock assets or
unmerged upstream changes are represented as local work.

## Validate and adapt

Use Node 26.15.0 and the qualified npm 12.2.3 distribution. From the standards
repository root, install its locked dependency repairs and verify the original
upstream security identity before selecting the local executable:

```sh
npm ci --prefix tooling/npm-cli --ignore-scripts --no-audit --no-fund
python3 tooling/npm-cli/audit_upstream_backport.py tooling/npm-cli/backport-manifest.json --installed tooling/npm-cli/node_modules/tar
export PATH="$PWD/tooling/npm-cli/node_modules/.bin:$PATH"
npm audit --prefix tooling/npm-cli --audit-level=low
npm audit --prefix tooling/npm-cli/build-tools --package-lock-only --audit-level=low
cd publishing/project-pages/overlay
npm ci --ignore-scripts
npm run lint
```

The pinned ESLint configuration checks only `static/js/index.js` for undefined
and unused names, unreachable code, constant conditions and invalid typeof
comparisons. Vendor JavaScript remains upstream-owned. The original #5 repair
passed ESLint 10.17.0 and native privacy checks, and independent review reran
ESLint. Receiving review also reran ESLint on Node 26.15.0/npm 12.2.3 successfully.
A browser UI check was not performed because no HTML/CSS changed.

For an exact reconstruction, check out the upstream common-base commit in a new
working directory, then apply `source-delta.patch` with `git apply --check`
before `git apply`. Inspect all workflow and repository identifiers before
enabling them for a new site. Retain attribution and validate the combined site
in a local browser before any separately authorized publication.
