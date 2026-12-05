terraform {
  required_version = ">= 1.6.0"

  required_providers {
    proxmox = {
      source = "bpg/proxmox"
      # A range, not a pin: the lock file that this module's own `tofu init` writes is what
      # actually pins the build, and committing it is what makes a plan reproducible.
      version = ">= 0.125.0, < 1.0.0"
    }
  }
}
