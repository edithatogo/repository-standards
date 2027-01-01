terraform {
  required_version = ">= 1.8.0"

  # Configure a remote backend (e.g. backend "s3" or "gcs") before running apply in CI.
  backend "local" {}

  required_providers {
    github = {
      source  = "integrations/github"
      version = "~> 6.6"
    }
  }
}

provider "github" {
  owner = var.github_owner
}

variable "github_owner" {
  description = "GitHub owner or organization managing repository settings."
  type        = string
  default     = "edithatogo"
}
