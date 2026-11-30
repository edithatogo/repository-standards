# Reusable CI command and coverage boundaries

The Python, data and Node reusable workflows accept caller-maintained Bash
programmes. Keep those programmes in reviewed workflow source. Never construct
them from pull-request titles, branch descriptions, issue text, comments or other
untrusted event values.

Passing a programme through an environment variable does not make its contents
safe. These workflows deliberately execute that programme in a separate Bash
process. The security boundary is the read-only build job and the separation of
coverage-upload authority.

## Execution and permissions

| Job | Authority | Work performed |
|---|---|---|
| test | contents: read | Checkout, language setup, caller installation/tests and report staging |
| coverage | contents: read; id-token: write | Fresh checkout for metadata, exact same-run report download and the pinned Codecov uploader |

Every checkout disables credential persistence. The coverage job executes no
caller command, package installer, local action or restored dependency cache.
Codecov receives one explicit report with search, file-fixing and plugins
disabled. It retains normal uploader integrity validation.

The programme runs with Bash error handling and pipefail enabled. Compound
commands, working-directory changes, environment assignments, multiline code
and quoted arguments remain supported. An unhandled nonzero command or pipeline status fails the step. Bash still
permits deliberate failure handling through conditions and AND/OR lists; do not
use that handling to hide a failed test. Do not rely on a successful final
pipeline command hiding an earlier failure.

For example, a caller can retain a literal compound command:

~~~yaml
with:
  test-command: >-
    python -m pytest --cov --cov-report=xml &&
    python -m example validate
~~~

This is trusted workflow code. It is not a data-only command API or a sandbox
for arbitrary programmes. The hosted runner and the pinned third-party actions
remain trusted execution dependencies.

## Declared coverage reports

| Reusable workflow | Default coverage-file | Canonical uploaded filename |
|---|---|---|
| python-ci.yml | coverage.xml | coverage.xml |
| data-ci.yml | coverage.xml | coverage.xml |
| node-ci.yml | coverage/lcov.info | lcov.info |

A custom command may set coverage-file to one report it produces. The build job
copies that report to a fixed temporary filename. Missing reports fail the job;
the privileged uploader never falls back to searching the checkout.

The artifact name includes the run ID and run attempt. When a caller invokes
the same language workflow more than once in one run, provide a distinct
coverage-artifact-name for each invocation or matrix entry. The uploader selects
the immutable artifact ID returned by its own successful build job. An absent
ID is replaced by the invalid ID zero so the download action fails instead of
falling back to downloading all artifacts. The download checks the provider digest and writes into
a dedicated temporary directory.

Only the report crosses the job boundary. Its contents are data; they are not
proof that tests were truthful or independently reviewed. The uploaded artifact
is retained for one day.

## Adoption and evidence

Existing consumers use immutable workflow pins. This central change does not
update those pins or qualify a consumer's hosted coverage upload. When updating a
consumer pin, verify its declared report path, Bash pipeline behaviour, unique
artifact name where needed, and actual Codecov acceptance.

The executable regression suite reads the actual YAML wrappers. It exercises
default quoted installation arguments, compound/multiline commands, directory
changes, literal metacharacters, explicit failures, pipeline failures, missing
reports and report paths containing spaces. It also checks that caller code
cannot share the uploader's OIDC permissions.

See the [alert remediation record](../conductor/code-scanning-remediation-20261129.md)
for exact source and qualification status.
