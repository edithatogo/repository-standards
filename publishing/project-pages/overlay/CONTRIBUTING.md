# Contributing to Academic-project-page-template

This repository is an academic project-page template built from HTML, CSS, JavaScript, and static assets. Read the [README](README.md) before changing the page structure, components, or reuse instructions.

## Before you start

Search existing issues and pull requests before starting, and discuss substantial changes or new dependencies in an issue. Use an issue template when one is offered. For a bug, include the affected commit or version, environment, a minimal reproduction, and expected versus observed behavior; remove sensitive information from logs and screenshots.

## Development and validation

Edit [index.html](index.html) and the relevant assets, then preview the page in a browser using a suitable local static-file workflow. There is no package manifest or project-wide build/test command at the root. The template-owned JavaScript entrypoint has a narrow ESLint check; bundled vendor code is excluded. Run `npx --yes --package eslint@10.17.0 eslint static/js/index.js`, or install pre-commit and run its configured hooks. Node 20.19+, 22.13+, or 24+ is required by this ESLint release. This source check does not replace a browser preview. Record how you previewed the change and any browser limitations.

Check layout at narrow and wide widths, keyboard navigation, image descriptions, headings, links, and embedded media as applicable. Use a small representative paper example with shareable figures and fictional or authorized author details. Preserve compatibility with the template's documented use on a static site, and keep URLs and asset paths portable.

The README identifies upstream components and the website license. Retain that attribution and the applicable asset-specific notices. Preparing a template change or local preview does not require publishing a new site.

## Pull requests

Work on a focused branch from the current default branch. Open a pull request explaining the problem, the resulting behavior, and any compatibility or data-format changes. Link the relevant issue and complete any existing PR template.

Add focused regression coverage for changed behavior and update affected examples or documentation. Describe the checks actually run, their results, and any checks you could not run. For documentation-only changes, verify links, examples, and rendered formatting. Use the repository's existing checks and review/merge process; preserve required checks and resolve actionable feedback without weakening the checks.

## Security and sensitive information

Follow the [account security policy](https://github.com/edithatogo/.github/blob/main/SECURITY.md). Report vulnerabilities privately through the repository's **Report a vulnerability** option if available; otherwise request a private reporting contact without posting exploit details. Never include credentials, personal information, restricted datasets, or confidential records in issues, commits, fixtures, or diagnostic output.

## Licensing and conduct

Be respectful and constructive, and follow the [account code of conduct](https://github.com/edithatogo/.github/blob/main/CODE_OF_CONDUCT.md). Preserve attribution and third-party notices. Contribute only material you are entitled to share; resolve unclear permissions before adding third-party content. This guide does not change licensing terms or introduce a CLA or DCO requirement.

## References

- [GitHub contribution guideline conventions](https://docs.github.com/en/communities/setting-up-your-project-for-healthy-contributions/setting-guidelines-for-repository-contributors)
- [OpenSSF contribution and quality criteria](https://www.bestpractices.dev/en/criteria)
