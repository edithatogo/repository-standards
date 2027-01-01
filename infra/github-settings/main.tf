resource "github_repository" "repository_standards" {
  name        = "repository-standards"
  description = "Reusable CI/CD, security, coverage, dependency, and solo-maintainer standards."
  visibility  = "public"

  has_issues   = true
  has_wiki     = false
  has_projects = false

  allow_squash_merge     = true
  allow_merge_commit     = false
  allow_rebase_merge     = false
  allow_auto_merge       = true
  allow_update_branch    = true
  delete_branch_on_merge = true

  lifecycle {
    prevent_destroy = true
  }
}

resource "github_repository_ruleset" "main" {
  name        = "main"
  repository  = github_repository.repository_standards.name
  target      = "branch"
  enforcement = "active"

  conditions {
    ref_name {
      include = ["~DEFAULT_BRANCH"]
      exclude = []
    }
  }

  rules {
    deletion                = true
    non_fast_forward        = true
    required_linear_history = true

    pull_request {
      dismiss_stale_reviews_on_push     = false
      require_code_owner_review         = false
      require_last_push_approval        = false
      required_approving_review_count   = 0
      required_review_thread_resolution = true
    }

    required_status_checks {
      strict_required_status_checks_policy = false

      required_check {
        context = "policy-gate"
      }
      required_check {
        context = "Analyze (actions)"
      }
      required_check {
        context = "Analyze (python)"
      }
    }
  }

  lifecycle {
    prevent_destroy = true
  }
}
