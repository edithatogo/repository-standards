# Maintenance GitHub App token

Deterministic post-steps in the generated agent workflows mint a short-lived
GitHub App installation token with the pinned
`actions/create-github-app-token` action (see `scripts/compile_aw.py`) when
the app is configured. Until then they fall back to `secrets.GH_PAT` for
PR-creating agents, or to the workflow `GITHUB_TOKEN` otherwise, so nothing
breaks before the app exists.

An app token is not subject to the `GITHUB_TOKEN` restrictions that block
cross-repository writes, changes to workflow files, and CI runs triggered by
bot pushes and pull requests. Minting sets `owner` without `repositories`,
so the token covers every repository the app is installed on.

## Create the app (Dylan, once)

1. GitHub > Settings > Developer settings > GitHub Apps > New GitHub App.
2. Name it e.g. `edithatogo-maintenance`; homepage can be this repository.
3. Uncheck Active under Webhook (no webhook is needed).
4. Repository permissions: Contents, Pull requests, Issues, Checks,
   Actions and Workflows: Read and write. Metadata: Read-only.
   Leave every other permission at No access.
5. Where can this GitHub App be installed: Only on this account.
6. Create the app, then Generate a private key and download the `.pem`.
7. Note the numeric App ID on the app settings page.

## Install and configure

1. Install the app (app settings > Install App) on `edithatogo` and select
   All repositories, or at least every repository the agents maintain.
   Cross-repository writes only work for installed repositories.
2. In each caller repository (or once as account/organization variables
   and secrets where available):
   - Actions variable `MAINTENANCE_APP_ID` = the numeric App ID.
   - Actions secret `MAINTENANCE_APP_PRIVATE_KEY` = the full `.pem` contents.
3. Callers of the reusable agent workflows must pass the secret, either
   `secrets: inherit` or explicitly:

   ```yaml
   secrets:
     MAINTENANCE_APP_PRIVATE_KEY: ${{ secrets.MAINTENANCE_APP_PRIVATE_KEY }}
   ```

Set the variable and the secret together. Minting is skipped while
`MAINTENANCE_APP_ID` is empty (fallback above); if the ID is set but the
private key is missing or wrong, the mint step fails loudly instead of
silently publishing with a weaker token.

## Verify

Run any agent workflow (or the publisher canary in
`agent-setup-validator.yml` with `publisher_canary` set) and check the
`Mint maintenance GitHub App token` step succeeds and the publish step
authenticates as the app. Rotate the private key from the app settings
page if it is ever exposed; delete the old key after updating the secret.

