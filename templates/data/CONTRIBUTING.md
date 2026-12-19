# Contributing

## Development

Use Python 3.15.3, uv 0.13.15 and GNU Make. The package supports Python
3.14 or newer; the checked-in interpreter version defines the qualified baseline.
Install the pinned environment tool in an isolated environment once:

```sh
python3.15 -m venv .tooling
.tooling/bin/python -m pip install --require-hashes -r requirements-tools.txt
export PATH="$PWD/.tooling/bin:$PATH"
```

The committed `uv.lock` records runtime and test dependency versions and hashes.
`pyproject.toml` also pins and hashes isolated build dependencies, including the
editable-install helper. Hash enforcement uses uv's experimental build-dependency
hash setting; keep the tested uv version until an upgrade is qualified. Update
constraints and regenerate the lock together when changing dependencies.

Use four-space Python indentation. Prefer synthetic or appropriately licensed test fixtures. Document each input's origin, rights and checksum in `data/README.md`. Configure logging only at the pipeline entry point, and never include source records, credentials or direct personal data in logs.

See [BOOTSTRAP.md](BOOTSTRAP.md) when creating a new project from this starter.

## Validation

```sh
make verify
```

This checks lock freshness, installs the declared test extra, runs the transformation and structured-logging tests with coverage, and builds source and wheel distributions using the hashed build constraints. Record data validation, source rights, checksums and publication evidence separately; passing code tests does not establish those properties. CI additionally uploads coverage through Codecov OIDC.

For faster local iteration after `uv sync --locked --extra test`, use the opt-in
fast selection target, which skips coverage/build steps and excludes tests
marked `@pytest.mark.slow`:

```sh
make test-fast
```

`pyproject.toml` scopes default discovery to `tests/` (`testpaths = ["tests"]`)
and enforces registered markers (`--strict-markers`). `make verify` and CI
always run the complete test suite including `slow` tests.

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
