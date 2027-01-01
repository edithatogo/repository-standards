# GitHub Settings & Rulesets (OpenTofu)

Declarative source of truth for `edithatogo/repository-standards` repository
settings and the `main` branch ruleset, replacing drift-prone bespoke scripts
once existing resources are imported with zero diff.

## Bootstrap (Import Before Apply)

```bash
cd infra/github-settings
tofu init
tofu import github_repository.repository_standards repository-standards
tofu import github_repository_ruleset.main repository-standards:<RULESET_ID>
tofu plan
```

Only run `tofu apply` after `tofu plan` shows zero unintended drift against
the live GitHub settings (`delete_branch_on_merge = true`, linear squash-only
merges, `required_review_thread_resolution = true`, and required checks).
