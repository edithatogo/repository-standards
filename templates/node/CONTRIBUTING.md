# Contributing

## Development

Use Node 26.15.0 LTS, npm 12.2.3 and GNU Make. The interpreter is declared in
`.node-version`; npm is declared in `package.json`. Install the declared npm
version once, then the harness installs dependencies from the committed lockfile:

```sh
npm install --global npm@12.2.3
```

Use the committed npm test script and lockfile. Keep tests deterministic, avoid global logging setup in libraries and add regression cases for changed behaviour.

See [BOOTSTRAP.md](BOOTSTRAP.md) when creating a new project from this starter.

## Validation

```sh
make verify
```

The test script uses Node's built-in test runner and experimental coverage
reporter to write LCOV for `src/**`, including source files never loaded by the
tests. This removes a separate coverage dependency. Keep the declared Node
version until upgrades are qualified. The initial repository contains only a
smoke scaffold; an empty source report does not establish application coverage. CI additionally uploads that output through Codecov OIDC. Report dependency installation, tests and provider upload as separate outcomes.

Record the command, tool versions and outcome in the pull request. Distinguish
passed, failed, skipped and unavailable checks; include a hosted run link when
available. Required automated checks must pass before integration.

## Pull requests

Use a focused branch such as `fix/short-summary`, `feat/short-summary` or
`docs/short-summary`. Explain the problem and resulting behaviour, link related
issues, and include the validation evidence. Keep commits reviewable and update
affected documentation, examples and tests with the change. Identify any
compatibility, generated-output, release or data impact.

The repository has one maintainer. Automated review and required checks replace
mandatory human approval; do not add a second-reviewer, team or CODEOWNERS gate.
Preserve unrelated work and existing security/publication requirements.

## Security and support

Use the repository's issue chooser for reproducible bugs or scoped proposals.
For usage questions, include a minimal safe example and what you have already
tried. Follow [SECURITY.md](SECURITY.md) for vulnerabilities; do not put private
data, credentials or sensitive exploit details in public issues or logs.

Follow the account's
[code of conduct](https://github.com/edithatogo/.github/blob/main/CODE_OF_CONDUCT.md).
When adopting this template under a different owner, replace this link with the
new project's policy and verify its support and private-reporting routes.
