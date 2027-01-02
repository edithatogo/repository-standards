#!/bin/sh
# A change in multi-gitter's disposable clone; refuse every non-preview execution.
set -eu
test "${DRY_RUN:-}" = true
test -f README.md
test ! -L README.md
printf '\n<!-- repository-standards native dry-run qualification -->\n' >>README.md
