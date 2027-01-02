# Partition 2 (registry settings): extend declarative GitHub settings from
# repository-standards alone to every repository in the registry.
# repository-standards keeps its imported singleton resources in main.tf;
# every other registry repository is managed here, so coverage is the
# singleton plus this for_each, i.e. the whole registry.
# The registry ruleset is additive: it never removes or relaxes an existing
# per-repository ruleset or required check (no gate weakening), and it does
# not invent required-check contexts for repositories that do not report
# them. Defaults are declared in registry/github-settings.json.
locals {
  registry       = jsondecode(file("${path.module}/../../registry/repositories.json"))
  settings       = jsondecode(file("${path.module}/../../registry/github-settings.json"))
  merge          = local.settings.defaults.merge
  ruleset        = local.settings.defaults.ruleset
  bypass         = local.settings.defaults.bypass_actors[0]
  registry_names = sort([for entry in local.registry.repositories : trimprefix(entry.repository, "${local.settings.owner}/")])
  managed_names  = toset([for name in local.registry_names : name if name != "repository-standards"])
}

check "registry_coverage" {
  assert {
    condition     = contains(local.registry_names, "repository-standards") && length(local.managed_names) == length(local.registry_names) - 1
    error_message = "Registry coverage must be repository-standards (singleton) plus every other registry repository (for_each)."
  }
}

import {
  for_each = local.managed_names
  to       = github_repository.registry[each.key]
  id       = each.key
}

resource "github_repository" "registry" {
  for_each = local.managed_names

  name                        = each.key
  allow_squash_merge          = local.merge.allow_squash_merge
  allow_merge_commit          = local.merge.allow_merge_commit
  allow_rebase_merge          = local.merge.allow_rebase_merge
  allow_auto_merge            = local.merge.allow_auto_merge
  allow_update_branch         = local.merge.allow_update_branch
  delete_branch_on_merge      = local.merge.delete_branch_on_merge
  squash_merge_commit_title   = local.merge.squash_merge_commit_title
  squash_merge_commit_message = local.merge.squash_merge_commit_message

  lifecycle {
    prevent_destroy = true
    ignore_changes  = [description, homepage_url, topics, visibility]
  }
}

resource "github_repository_ruleset" "registry" {
  for_each = local.managed_names

  name        = local.ruleset.name
  repository  = github_repository.registry[each.key].name
  target      = local.ruleset.target
  enforcement = local.ruleset.enforcement

  bypass_actors {
    actor_id    = local.bypass.actor_id
    actor_type  = local.bypass.actor_type
    bypass_mode = local.bypass.bypass_mode
  }

  conditions {
    ref_name {
      include = local.ruleset.include
      exclude = local.ruleset.exclude
    }
  }

  rules {
    deletion                = local.ruleset.deletion
    non_fast_forward        = local.ruleset.non_fast_forward
    required_linear_history = local.ruleset.required_linear_history
    required_signatures     = local.ruleset.required_signatures

    pull_request {
      required_approving_review_count   = local.ruleset.pull_request.required_approving_review_count
      dismiss_stale_reviews_on_push     = local.ruleset.pull_request.dismiss_stale_reviews_on_push
      require_code_owner_review         = local.ruleset.pull_request.require_code_owner_review
      require_last_push_approval        = local.ruleset.pull_request.require_last_push_approval
      required_review_thread_resolution = local.ruleset.pull_request.required_review_thread_resolution
      allowed_merge_methods             = local.ruleset.pull_request.allowed_merge_methods
    }
  }

  lifecycle {
    prevent_destroy = true
  }
}

output "registry_repository_names" {
  description = "Every registry repository covered by declarative GitHub settings (singleton plus for_each)."
  value       = local.registry_names
}

output "registry_managed_repository_count" {
  description = "Count of registry repositories managed by the for_each resources in registry.tf."
  value       = length(local.managed_names)
}
