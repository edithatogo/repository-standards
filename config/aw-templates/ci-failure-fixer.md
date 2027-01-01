---
on:
  pull_request:
    types: [labeled]
permissions:
  contents: read
  pull-requests: read
  actions: read
safe-outputs:
  create-pull-request:
    max: 1
  add-comment:
    max: 1
---

# CI Failure Fixer

## Purpose
Diagnoses failing pull request checks and proposes the smallest verified code or configuration fix as a candidate pull request.

## Trigger
Apply the `agent:ci-failure-fixer` label to a non-fork pull request with failing checks, or run manually via `workflow_dispatch`.

## Instructions
1. Inspect `$RUNNER_TEMP/context.json` (especially `failed_checks` and `pull_request` details) and `$RUNNER_TEMP/pr.diff`.
2. Identify the root cause of the failing check without weakening tests, linters, or security scanners.
3. Make the smallest complete edit needed to fix the failure.
4. Re-run the relevant local test or syntax check command when available.
5. Summarize the root cause, fix, and verification result in `$RUNNER_TEMP/agent_report.md`.

## Expected Output
- A minimal verified diff proposing a fix for the failing check, plus a concise Markdown summary.

## Customization Notes
- None.
