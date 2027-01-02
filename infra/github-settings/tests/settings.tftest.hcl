mock_provider "github" {
  mock_resource "github_repository" {
    defaults = { repo_id = 1318044577 }
  }
  mock_resource "github_repository_ruleset" {
    defaults = { ruleset_id = 29688322 }
  }
}

run "preserves_received_repository_policy" {
  command = plan

  assert {
    condition = (
      github_repository.repository_standards.allow_squash_merge &&
      !github_repository.repository_standards.allow_merge_commit &&
      !github_repository.repository_standards.allow_rebase_merge &&
      github_repository.repository_standards.allow_auto_merge &&
      github_repository.repository_standards.allow_update_branch &&
      github_repository.repository_standards.delete_branch_on_merge &&
      github_repository.repository_standards.squash_merge_commit_title == "PR_TITLE" &&
      github_repository.repository_standards.squash_merge_commit_message == "PR_BODY"
    )
    error_message = "Preserve the received repository merge settings."
  }

  assert {
    condition = (
      github_repository_ruleset.main.name == "f02-default-branch-protection" &&
      github_repository_ruleset.main.enforcement == "active" &&
      github_repository_ruleset.main.target == "branch" &&
      github_repository_ruleset.main.conditions[0].ref_name[0].include == tolist(["~DEFAULT_BRANCH"]) &&
      length(github_repository_ruleset.main.conditions[0].ref_name[0].exclude) == 0 &&
      length(github_repository_ruleset.main.bypass_actors) == 0 &&
      github_repository_ruleset.main.rules[0].deletion &&
      github_repository_ruleset.main.rules[0].non_fast_forward &&
      github_repository_ruleset.main.rules[0].required_linear_history
    )
    error_message = "Preserve the received default-branch protection and no-bypass boundary."
  }

  assert {
    condition = (
      github_repository_ruleset.main.rules[0].pull_request[0].allowed_merge_methods == tolist(["squash"]) &&
      github_repository_ruleset.main.rules[0].pull_request[0].dismiss_stale_reviews_on_push &&
      github_repository_ruleset.main.rules[0].pull_request[0].required_review_thread_resolution &&
      !github_repository_ruleset.main.rules[0].pull_request[0].require_code_owner_review &&
      !github_repository_ruleset.main.rules[0].pull_request[0].require_last_push_approval &&
      github_repository_ruleset.main.rules[0].pull_request[0].required_approving_review_count == 0
    )
    error_message = "Keep squash-only receiving, resolved threads and zero mandatory human approvals."
  }

  assert {
    condition = (
      github_repository_ruleset.main.rules[0].required_status_checks[0].strict_required_status_checks_policy &&
      !github_repository_ruleset.main.rules[0].required_status_checks[0].do_not_enforce_on_create &&
      toset([for check in github_repository_ruleset.main.rules[0].required_status_checks[0].required_check : "${check.context}:${check.integration_id}"]) == toset([
        "policy-gate:15368", "Analyze (actions):15368", "Analyze (python):15368"
      ])
    )
    error_message = "Preserve strict checks and their exact GitHub Actions app bindings."
  }
}

run "rejects_another_repository_identity" {
  command = plan
  override_resource {
    target = github_repository.repository_standards
    values = { repo_id = 1 }
  }
  expect_failures = [github_repository.repository_standards]
}

run "rejects_another_ruleset_identity" {
  command = plan
  override_resource {
    target = github_repository_ruleset.main
    values = { ruleset_id = 1 }
  }
  expect_failures = [github_repository_ruleset.main]
}
