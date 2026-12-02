"""Render a small consumer caller; no installation, network or remote mutation."""

import argparse
import json
import re
from pathlib import Path

from merge_conflict_controller import ControllerError, require_sha


def render(revision, default_branch):
    require_sha(revision)
    if (type(default_branch) is not str or not re.fullmatch(r'[A-Za-z0-9_./-]{1,200}', default_branch)
            or any(part in ('', '.', '..') for part in default_branch.split('/'))):
        raise ControllerError('invalid_default_branch')
    # The source pin is repeated deliberately: the reusable workflow and the
    # checked-out central implementation must be the same reviewed revision.
    return '''name: Merge conflict reconciliation

on:
  pull_request_target: # zizmor: ignore[dangerous-triggers] Read-only observer; central source only; no PR execution or inherited secrets.
    types: [opened, reopened, synchronize, edited, closed, ready_for_review, converted_to_draft, labeled, unlabeled]
  push:
    branches: [DEFAULT_BRANCH]
  workflow_run: # zizmor: ignore[dangerous-triggers] Wakeup only; no triggering-run artifacts, code or success-based authority.
    workflows: ['*']
    types: [requested, completed]
  workflow_dispatch:
  schedule:
    - cron: '23 3 * * *'

permissions:
  contents: read
  pull-requests: read

concurrency:
  group: merge-conflict-reconciliation
  cancel-in-progress: false

jobs:
  reconcile:
    if: >-
      github.event_name != 'workflow_run' ||
      (github.event.workflow_run.name != 'Merge conflict reconciliation' &&
       github.event.workflow_run.name != 'Estate merge conflict reconciliation' &&
       github.event.workflow_run.name != 'Reusable merge conflict reconciliation')
    uses: edithatogo/repository-standards/.github/workflows/reusable-merge-conflict-reconcile.yml@REVISION
    with:
      standards_revision: REVISION
'''.replace('DEFAULT_BRANCH', json.dumps(default_branch)).replace('REVISION', revision)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--revision', required=True)
    parser.add_argument('--default-branch', required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args(argv)
    output = render(args.revision, args.default_branch)
    with args.output.open('x', encoding='utf-8') as stream:
        stream.write(output)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
