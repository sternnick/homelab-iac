variable "node" {
  description = "Proxmox node the guests are placed on."
  type        = string

  validation {
    condition     = length(var.node) > 0
    error_message = "The node must be named; there is no default, because a placement guess is a wrong placement."
  }
}

variable "template_vm_id" {
  description = "VM ID of an existing cloud-init template to clone. This module does not build templates."
  type        = number

  validation {
    condition     = var.template_vm_id >= 100
    error_message = "Proxmox reserves VM IDs below 100."
  }
}

variable "datastore" {
  description = "Datastore for the clone's disks and the cloud-init drive."
  type        = string
  default     = "local-lvm"
}

variable "bridge" {
  description = "Bridge or SDN VNet the guest attaches to. A variable, never a constant: the bridge is the interesting part of an estate."
  type        = string
  default     = "vmbr0"
}

variable "gateway" {
  description = "Default gateway handed to cloud-init."
  type        = string
}

variable "dns_domain" {
  description = "Search domain handed to cloud-init."
  type        = string
  default     = "example.internal"
}

variable "dns_servers" {
  description = "Resolvers handed to cloud-init."
  type        = list(string)
  default     = []
}

variable "cloud_init_user" {
  description = "The account cloud-init creates."
  type        = string
  default     = "deploy"
}

variable "ssh_public_keys" {
  description = "Public keys installed for the cloud-init user. Deliberately has no default: an empty list is a decision, not an accident."
  type        = list(string)
  default     = []

  validation {
    condition     = alltrue([for key in var.ssh_public_keys : startswith(key, "ssh-")])
    error_message = "Every entry must be a public key beginning with ssh-. The repository's identity gate refuses key material in a file; pass these as a variable."
  }
}

variable "tags" {
  description = "Tags applied to every guest, in addition to each instance's own."
  type        = list(string)
  default     = ["iac"]
}

variable "on_boot" {
  description = "Start the guest with the host. Default true, because a guest that does not come back after a hypervisor reboot looks like a network fault and is neither."
  type        = bool
  default     = true
}

variable "instances" {
  description = <<-EOT
    The guests to create. Keys are names; vm_id, sizing and address are explicit, because a
    guessed VM ID is a collision and a guessed address is a duplicate.
  EOT
  type = map(object({
    vm_id        = number
    cores        = number
    memory_mb    = number
    disk_gb      = number
    ipv4_address = string
    tags         = optional(list(string), [])
    started      = optional(bool, true)
  }))

  validation {
    condition     = alltrue([for name, vm in var.instances : vm.vm_id >= 100])
    error_message = "Proxmox reserves VM IDs below 100."
  }

  validation {
    condition     = alltrue([for name, vm in var.instances : vm.cores >= 1 && vm.cores <= 64])
    error_message = "cores must be between 1 and 64."
  }

  validation {
    condition     = alltrue([for name, vm in var.instances : vm.memory_mb >= 512])
    error_message = "memory_mb must be at least 512."
  }

  validation {
    condition     = alltrue([for name, vm in var.instances : vm.disk_gb >= 8])
    error_message = "disk_gb must be at least 8."
  }

  validation {
    # Prefix length is required, on purpose: an address without one is the classic way to get a
    # guest that can reach its gateway and nothing else.
    condition     = alltrue([for name, vm in var.instances : can(cidrhost(vm.ipv4_address, 0))])
    error_message = "ipv4_address must be CIDR notation, for example 192.0.2.10/24."
  }
}
