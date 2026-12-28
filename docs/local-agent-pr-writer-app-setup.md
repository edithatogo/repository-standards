# Dedicated PR-writer GitHub App setup

Pull requests opened with the default `GITHUB_TOKEN` do not trigger standard
`pull_request` workflows (such as `policy-gate` and `zizmor`) because of
GitHub's anti-recursion rule. This guide configures a dedicated, strictly
least-privilege GitHub App so validated local-agent maintenance PRs can trigger
normal pull-request CI without widening any existing credential.

## Why a separate App is required

- **`edithatogo-estate-audit` stays strictly read-only:** As documented in
  [estate-audit-app-setup.md](estate-audit-app-setup.md), the estate audit App
  holds estate-wide `administration: read` and security-alert read access and
  rejects any write grant in code.
- **`GH_PAT` is too broad:** As documented in
  [automatic-pr-branch-updates.md](automatic-pr-branch-updates.md), `GH_PAT`
  holds estate-wide `workflows: write` access for PR branch updates and must not
  be exposed to maintenance candidate publication.
- **Dedicated PR-writer App:** Holds only `contents: write`,
  `pull_requests: write`, and implicit `metadata: read` on selected
  repositories—with no `workflows`, `issues`, `administration`, or alert access.

## App registration settings

Create a private GitHub App owned by `edithatogo` matching the reviewed
[registration configuration](../config/local-agent-pr-writer-app.json):

| Setting | Value |
| --- | --- |
| App name | `edithatogo-local-agent-pr-writer` |
| Homepage URL | `https://github.com/edithatogo/repository-standards` |
| Visibility | Private (`public: false`) |
| Webhooks | Disabled (`webhooks_enabled: false`) |
| Events / OAuth / org / user permissions | None |
| Repository permissions | **Contents: Read and write**, **Pull requests: Read and write** (plus implicit **Metadata: Read-only**) |
| Installation scope | **Only select repositories** (explicitly select authorized target repos) |

Generate an RSA private key in the App settings and store it directly in
GitHub Actions secrets; never commit keys or paste them into chat, issues, or
run inputs.

## Repository Actions settings

Configure these settings under **Settings → Secrets and variables → Actions** on
each enrolled repository:

| Setting | Kind | Value |
| --- | --- | --- |
| `LOCAL_AGENT_PR_APP_ID` | Repository variable | Numeric ID of `edithatogo-local-agent-pr-writer` |
| `LOCAL_AGENT_PR_APP_INSTALLATION_ID` | Repository variable | Numeric installation ID for this owner |
| `LOCAL_AGENT_PR_APP_INSTALLATION_SELECTION` | Repository variable (optional) | `selected` (default); set `all` only after explicit approval of an all-repositories installation |
| `LOCAL_AGENT_PR_APP_PRIVATE_KEY` | Repository secret | Full unencrypted RSA PEM private key generated for the App |

## Security and fail-closed guarantees

[`scripts/local_agent_pr_credential.py`](../scripts/local_agent_pr_credential.py)
reuses the RS256 `memfd_create` + OpenSSL JWT signer and strict API client from
[`scripts/estate_audit_credential.py`](../scripts/estate_audit_credential.py)
and enforces:

1. **Identity separation:** Refuses to run if `LOCAL_AGENT_PR_APP_ID` or
   `LOCAL_AGENT_PR_APP_INSTALLATION_ID` matches `ESTATE_AUDIT_APP_ID` or
   `ESTATE_AUDIT_INSTALLATION_ID`.
2. **Exact permission match:** Rejects any App or installation whose
   permissions differ from `{contents: write, metadata: read, pull_requests: write}`.
3. **Single-repository short-lived tokens:** Requests a token scoped strictly to
   `GITHUB_REPOSITORY_ID` and revokes it via `DELETE /installation/token` in a
   `finally` block even when a later step fails.
4. **Pre-mint validation:** Verifies branch naming (`^agent/maintenance-[a-z0-9-]+$`),
   non-default target branch, regular non-symlink patch file, size bounds, exact
   SHA-256 digest, clean worktree at `expected_base_sha`, no protected paths
   (`.github/workflows/**`, `.github/actions/**`, `SECURITY.md`, `CODEOWNERS`),
   no symlinks (`120000`) or submodules (`160000`), no binary diffs, line/file
   budgets, and `git diff --cached --check` **before** minting any token.
5. **Post-mint live checks and no-force push:** Rechecks live repository
   metadata (`id`, `full_name`, `owner`, `archived`, `disabled`,
   `has_pull_requests`, `private`) and verifies via `git ls-remote` that the
   base branch has not moved and the candidate branch does not already exist
   before pushing without `--force` and opening the PR with `gh pr create --body-file -`.
6. **Secret isolation:** Strips sensitive credential environment variables from
   child processes, never places tokens on subprocess command lines, and prints
   only fixed reason codes on expected failures.

## Verification command

After creating the App and configuring the repository variable/secret values,
verify minting, scope validation, and immediate revocation without modifying any
branch or opening a PR:

```sh
python3 -I scripts/local_agent_pr_credential.py check-config
```

You can also run the same check inside GitHub Actions without starting the LLM
or touching any branch:

```sh
gh workflow run local-agent-maintenance.yml --ref main -f verify_pr_writer_app=true
```

Expected stdout contains only sanitized JSON (`"status": "verified"`) with no
key or token material.

## Workflow integration

[`.github/workflows/local-agent-maintenance.yml`](../.github/workflows/local-agent-maintenance.yml)
is wired to use this helper automatically in `create-pr` (never passing
`LOCAL_AGENT_PR_APP_PRIVATE_KEY` to `route-model-tier` or `agent-maintenance`):

- **All three App settings present** (`LOCAL_AGENT_PR_APP_ID`,
  `LOCAL_AGENT_PR_APP_INSTALLATION_ID`, `LOCAL_AGENT_PR_APP_PRIVATE_KEY`):
  invokes `local_agent_pr_credential.py publish` with `--expected-remote-ref`,
  no-force push, and token revocation (no fallback to `GITHUB_TOKEN` on failure).
- **Partial App settings (1 or 2 present):** fails closed before pushing or
  opening a PR.
- **All three unset:** falls back cleanly to `GITHUB_TOKEN` with `ls-remote`
  ref verification and `credential.helper=!gh auth git-credential` (note that
  `GITHUB_TOKEN` PRs do not trigger `policy-gate` or `zizmor` automatically).

## Open activation gates

The following external steps remain before live CI-triggering PR creation is active:

1. **Create and install the GitHub App** in GitHub Settings using
   [`config/local-agent-pr-writer-app.json`](../config/local-agent-pr-writer-app.json).
2. **Configure repository Actions variables and secret** (`LOCAL_AGENT_PR_APP_ID`,
   `LOCAL_AGENT_PR_APP_INSTALLATION_ID`, and `LOCAL_AGENT_PR_APP_PRIVATE_KEY`).
3. **Run the hosted check-config dispatch** (`verify_pr_writer_app=true`) and
   a live canary PR verifying that `policy-gate`, `zizmor`, and CodeQL trigger
   automatically and the installation token is revoked cleanly.
