"""Render a small consumer caller; no installation, network or remote mutation."""

import argparse
import json
import re
from pathlib import Path
from string import Template

from merge_conflict_controller import ControllerError, require_sha


PR_TARGET_NAME = 'Merge conflict PR target reconciliation'
LEGACY_CONCURRENCY_GROUP = 'merge-conflict-reconciliation'
PENDING_CONCURRENCY_GROUP = 'merge-conflict-reconciliation-pending-v1'
OBSERVER_NAMES = frozenset({'Merge conflict reconciliation', 'Estate merge conflict reconciliation',
                            'Reusable merge conflict reconciliation', PR_TARGET_NAME})

OWNER_TARGET = """  pull_request_target:  # Owner and same repository only. No PR code or secrets.
    types: [opened, reopened, synchronize]"""
OWNER_GUARD = """(github.event_name != 'pull_request_target' ||
       (github.actor == github.repository_owner &&
        github.triggering_actor == github.repository_owner &&
        github.event.pull_request.user.login == github.repository_owner &&
        github.event.pull_request.head.repo.id == github.event.repository.id))"""
RUN_GUARD = """github.event_name != 'workflow_run' ||
      (github.event.workflow_run.name != 'Merge conflict reconciliation' &&
       github.event.workflow_run.name != 'Estate merge conflict reconciliation' &&
       github.event.workflow_run.name != 'Reusable merge conflict reconciliation')"""


def require_workflow_names(workflow_names):
    if (type(workflow_names) not in (list, tuple) or not 1 <= len(workflow_names) <= 8
            or any(type(name) is not str or not 1 <= len(name) <= 100
                   or name != name.strip() or any(ord(char) < 32 for char in name)
                   or any(char in name for char in '*?[]') or '${{' in name
                   or name in OBSERVER_NAMES for name in workflow_names)
            or len(set(workflow_names)) != len(workflow_names)):
        raise ControllerError('invalid_upstream_workflows')


def _owner_events():
    return OWNER_TARGET.replace('[opened, reopened, synchronize]',
                                '[opened, reopened, synchronize, edited, ready_for_review, '
                                'converted_to_draft, labeled, unlabeled]')


def _caller(revision, events, guard, *, uv_runtime, name='Merge conflict reconciliation',
            pr_note=False, retain_pending=False):
    if type(retain_pending) is not bool:
        raise ControllerError('invalid_retain_pending')
    # Both paths execute the same reviewed reusable source without PR checkout.
    return Template('''name: $NAME

on:
$EVENTS

permissions:
  contents: read
  pull-requests: read$PR_NOTE

concurrency:
  group: $GROUP$PENDING
  cancel-in-progress: false

jobs:
  reconcile:
    cache-mode: none
    if: >-
      $GUARD
    uses: edithatogo/repository-standards/.github/workflows/reusable-merge-conflict-reconcile$RUNTIME.yml@$REVISION
    with:
      standards_revision: $REVISION
''').substitute(NAME=name, EVENTS=events, REVISION=revision, GUARD=guard,
               PR_NOTE='  # Reads current PR mergeability without changing the PR.' if pr_note else '',
               RUNTIME='-uv' if uv_runtime else '',
               GROUP=PENDING_CONCURRENCY_GROUP if retain_pending else LEGACY_CONCURRENCY_GROUP,
               PENDING='\n  queue: max' if retain_pending else '')


def render(revision, default_branch, workflow_names, *, uv_runtime=False, owner_only_pr_target=False,
           complete_wakeups=False, separate_pr_target=False, retain_pending=False):
    require_sha(revision)
    if type(uv_runtime) is not bool:
        raise ControllerError('invalid_uv_runtime')
    if type(owner_only_pr_target) is not bool:
        raise ControllerError('invalid_owner_only_pr_target')
    if type(complete_wakeups) is not bool or (complete_wakeups and not owner_only_pr_target):
        raise ControllerError('invalid_complete_wakeups')
    if (type(separate_pr_target) is not bool
            or (separate_pr_target and not (owner_only_pr_target and complete_wakeups))):
        raise ControllerError('invalid_separate_pr_target')
    if (type(default_branch) is not str or not re.fullmatch(r'[A-Za-z0-9_./-]{1,200}', default_branch)
            or any(part in ('', '.', '..') for part in default_branch.split('/'))):
        raise ControllerError('invalid_default_branch')
    require_workflow_names(workflow_names)
    target = '  # Direct PR events do not execute here; completed CI wakes the trusted observer.'
    guard = RUN_GUARD
    if owner_only_pr_target and not separate_pr_target:
        target = _owner_events() if complete_wakeups else OWNER_TARGET
        nested_run = RUN_GUARD.replace('\n', '\n ')
        guard = f'{OWNER_GUARD} &&\n      ({nested_run})'
    events = Template('''$TARGET
  push:
    branches: [$DEFAULT_BRANCH]
  workflow_run:  # zizmor: ignore[dangerous-triggers] Wakeup only; no triggering-run artifacts, code or success-based authority.
    workflows: $UPSTREAM_WORKFLOWS
    types: [completed]
  workflow_dispatch:
  schedule:
    - cron: '23 3 * * *' ''').substitute(
        DEFAULT_BRANCH=json.dumps('**' if complete_wakeups else default_branch),
        TARGET=target, UPSTREAM_WORKFLOWS=json.dumps(list(workflow_names))).rstrip()
    return _caller(revision, events, guard, uv_runtime=uv_runtime, pr_note=owner_only_pr_target,
                   retain_pending=retain_pending)


def render_pr_target(revision, *, uv_runtime=False, retain_pending=False):
    """Separate owner-only entry point; source presence grants no Actions policy."""
    require_sha(revision)
    if type(uv_runtime) is not bool:
        raise ControllerError('invalid_uv_runtime')
    return _caller(revision, _owner_events(), OWNER_GUARD, uv_runtime=uv_runtime,
                   name=PR_TARGET_NAME, pr_note=True, retain_pending=retain_pending)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--revision', required=True)
    parser.add_argument('--default-branch', required=True)
    parser.add_argument('--workflow-name', action='append', required=True,
                        help='Exact consumer CI workflow name; repeat for up to eight upstream workflows')
    parser.add_argument('--uv-runtime', action='store_true',
                        help='Use the reviewed uv variant for consumers whose action policy requires it')
    parser.add_argument('--owner-only-pr-target', action='store_true',
                        help='Add direct events only with a verified owner-only policy on this caller')
    parser.add_argument('--complete-wakeups', action='store_true',
                        help='With owner-only PR events, observe eligibility/target edits and pushes to all branches')
    parser.add_argument('--retain-pending', action='store_true',
                        help='Retain up to 100 pending runs in a shared group isolated from legacy callers')
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--pr-target-output', type=Path,
                        help='With complete owner wakeups, write PR-target events to this separate caller')
    args = parser.parse_args(argv)
    output = render(args.revision, args.default_branch, args.workflow_name, uv_runtime=args.uv_runtime,
                    owner_only_pr_target=args.owner_only_pr_target, complete_wakeups=args.complete_wakeups,
                    separate_pr_target=args.pr_target_output is not None,
                    retain_pending=args.retain_pending)
    outputs = {args.output: output}
    if args.pr_target_output is not None:
        if args.output.resolve() == args.pr_target_output.resolve():
            raise ControllerError('invalid_split_outputs')
        outputs[args.pr_target_output] = render_pr_target(args.revision, uv_runtime=args.uv_runtime,
                                                       retain_pending=args.retain_pending)
    for path in outputs:
        if path.exists():
            raise FileExistsError(path)
    for path, content in outputs.items():
        with path.open('x', encoding='utf-8') as stream:
            stream.write(content)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
