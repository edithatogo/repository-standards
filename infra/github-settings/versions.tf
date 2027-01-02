terraform {
  required_version = "~> 1.13.0"

  # Bootstrap only. CI validation disables this backend; commissioning requires
  # an owned durable backend with qualified locking and recovery (see README).
  backend "local" {}

  required_providers {
    github = {
      source  = "integrations/github"
      version = "= 6.13.0"
    }
  }
}

provider "github" {
  owner = "edithatogo"
}
