resource "github_repository" "repository_standards" {
  name        = "repository-standards"
  description = "Reusable CI/CD, security, coverage, dependency, and solo-maintainer standards."
  visibility  = "public"

  has_issues      = true
  has_wiki        = false
  has_projects    = false
  has_discussions = false
  has_downloads   = false

  allow_squash_merge     = true
  allow_merge_commit     = false
  allow_rebase_merge     = false
  allow_auto_merge       = true
  allow_update_branch    = true
  delete_branch_on_merge = true
  allow_forking          = true

  squash_merge_commit_title   = "PR_TITLE"
  squash_merge_commit_message = "PR_BODY"
  merge_commit_title          = "MERGE_MESSAGE"
  merge_commit_message        = "PR_TITLE"
  web_commit_signoff_required = false

  lifecycle {
    prevent_destroy = true

    postcondition {
      condition     = self.repo_id == 1318044577
      error_message = "Only the imported edithatogo/repository-standards repository is managed here."
    }
  }
}

resource "github_repository_ruleset" "main" {
  name        = "f02-default-branch-protection"
  repository  = github_repository.repository_standards.name
  target      = "branch"
  enforcement = "active"

  # Owner (built-in admin role) bypass, pull-request only: never direct push.
  # All required checks below are unchanged (no gate weakening).
  bypass_actors {
    actor_id    = 5
    actor_type  = "RepositoryRole"
    bypass_mode = "pull_request"
  }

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
    required_signatures     = false

    pull_request {
      required_approving_review_count   = 0
      dismiss_stale_reviews_on_push     = true
      require_code_owner_review         = false
      require_last_push_approval        = false
      required_review_thread_resolution = true
      allowed_merge_methods             = ["squash"]
    }

    required_status_checks {
      strict_required_status_checks_policy = true
      do_not_enforce_on_create             = false

      required_check {
        context        = "policy-gate"
        integration_id = 15368
      }

      required_check {
        context        = "Analyze (actions)"
        integration_id = 15368
      }

      required_check {
        context        = "Analyze (python)"
        integration_id = 15368
      }
    }
  }

  lifecycle {
    prevent_destroy = true

    postcondition {
      condition     = self.ruleset_id == 29688322
      error_message = "Only the imported f02-default-branch-protection ruleset is managed here."
    }
  }
}
