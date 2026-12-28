---
name: github-estate-maintenance
description: >-
  Leverages edithatogo/repository-standards deterministic GitHub maintenance
  workflows, lists CLEAN pull requests via GraphQL, prunes unneeded Actions
  runs under the 20-job free-tier concurrency cap, audits CodeQL Default Setup
  against rulesets and branch protections, and signs PR commits via GraphQL
  createCommitOnBranch. Use when maintaining, auditing, triaging, or reviewing
  PRs across edithatogo GitHub repositories, or from Hermes Agent cron jobs on
  a NAS or another machine.
---

# GitHub Estate Maintenance

Portable runbook and stdlib-only scripts for operating the `edithatogo` public
GitHub estate safely using deterministic workflows from
`edithatogo/repository-standards` and GraphQL-first tooling.

## Hard Safety Rules

- **Public repositories only.** Skip private repositories, forks, archives
  and disabled repositories. Only PR-enabled repositories qualify for PR work.
- **Never bypass branch protection or rulesets**: never use `gh pr merge --admin`,
  never force-push unsigned commits where `required_signatures` is enabled, and
  never run `git rebase -i`.
- **GraphQL-first**: prefer `gh api graphql` over REST (`core` 5000/hr hits
  rate limits quickly during estate sweeps). Always paginate repository queries
  with `first: 15` when requesting `mergeStateStatus` to avoid HTTP 502 timeouts.
- **Dry-run by default**: every mutating script in `scripts/` runs read-only
  unless `--apply` is explicitly passed.

## Central Deterministic Workflows (`edithatogo/repository-standards`)

| Workflow | Mode / Vars | Concurrency | Safe Dispatch Rule |
|---|---|---|---|
| `estate-pr-automerge.yml` | cron `41 */2 * * *` | 1 job | Dispatch read-only when idle. Scheduled merge guards only act with `ESTATE_PR_AUTOMERGE_MODE=apply` on verified owner PRs labelled `automerge`. |
| `estate-merge-conflicts.yml` | `mode=reconcile`, cron `41 */6 * * *` | 1 job | Safe to dispatch when idle (`queued`/`in_progress` == 0). |
| `auto-update-prs.yml` | cron `7,37 * * * *`, public scope only | 1 job | Keep commissioning separate. Only opted-in owner PRs with verified passing checks can receive a native update. Dependency managers retain their own branches. |

**Do NOT bulk-dispatch downstream per-repo CI workflows** across all public
repos: GitHub's free-tier cap is **20 concurrent jobs account-wide**.

## Assigned writer

Follow the [public write procedure](../../docs/agentic-development.md#public-maintenance-writes)
for conflicts, PR integration, quality, safety, privacy, documentation, issues
and Conductor work. Keep reviewer sessions read-only. For an authorized
single consumer PR, use the existing guard on the received central revision.
Bind the inputs to the public repository, PR number and reviewed head.

```bash
gh workflow run estate-pr-automerge.yml --repo edithatogo/repository-standards --ref main \
  -f apply=true -f repository="${public_repo:?}" -f pull_request="${pr_number:?}" \
  -f expected_head="${reviewed_head:?}"
```

Check the receipt and the receiving branch. Dispatch alone proves neither
eligibility nor a merge. The single-repository guard owns the producer.

## Executable Helper Scripts

All scripts require only Python 3.10+ (stdlib only) and an authenticated `gh` CLI.

### 1. Inspect the public CLEAN queue

The local helper has no mutation flags. CLEAN is a triage signal. Use the
[central runbook](https://github.com/edithatogo/repository-standards/blob/main/docs/automatic-pr-branch-updates.md#public-merge-sweep)
for required checks, explicit opt-in and exact-head verification. The
dispatch helper's `--apply` only launches a read-only merge sweep.

```bash
python3 scripts/merge_clean_public_prs.py --owner edithatogo
```

### 2. Prune unneeded Actions runs under the 20-job cap
Cancels only:
- Stuck `queued` self-hosted `Offline AI security` runs
- Downstream `workflow_run` `Merge conflict reconciliation` cascades (outside `repository-standards`)
- Duplicate feature-branch `push` runs (`Agent Skill Conformance`, or branches with an open PR)
- `pull_request` runs whose head branch no longer has an open PR

Never cancels `pull_request` runs on open PRs (except `Offline AI security`) and
never cancels central estate workflows on `repository-standards`.

```bash
python3 scripts/prune_unneeded_runs.py --owner edithatogo
python3 scripts/prune_unneeded_runs.py --owner edithatogo --apply --out /tmp/pruned-runs.json
```

### 3. Trigger central estate workflows safely (skips if already active)
```bash
python3 scripts/trigger_estate_workflows.py --workflow estate-pr-automerge.yml
python3 scripts/trigger_estate_workflows.py --workflow estate-pr-automerge.yml --apply
python3 scripts/trigger_estate_workflows.py --workflow estate-merge-conflicts.yml --mode reconcile --apply
```

### 4. Audit CodeQL Default Setup vs rulesets / branch protections (1 GraphQL query)
```bash
python3 scripts/audit_codeql_rulesets_graphql.py --owner edithatogo
```

## Signing PR Commits When `required_signatures` Is Enabled

REST `POST /git/commits` creates unsigned commits. To create verified-signed
commits without touching local GPG keys:

1. Create a temporary branch at `origin/main` via GraphQL `createRef`.
2. Call GraphQL `createCommitOnBranch` with the base64-encoded file contents.
3. Verify `signature { isValid state }` is `VALID` and `git diff <old> <new>` is empty.
4. Force-update the PR branch directly to the signed OID via GraphQL `updateRef`
   (never push `main` directly onto an open PR branch, or GitHub auto-closes it).
5. Delete the temporary branch via GraphQL `deleteRef`.

## Installing on Any Machine / Hermes Agent (including `pleiadesnas`)

```bash
bash skills/github-estate-maintenance/scripts/install_skill.sh
# Or targeting a specific Hermes skills directory:
bash skills/github-estate-maintenance/scripts/install_skill.sh --hermes-dir /var/lib/hermesagent/.hermes/skills
```

Use the central schedules for PR maintenance. Keep local audits read-only.
Do not schedule a second merge, branch update or cancellation writer.
