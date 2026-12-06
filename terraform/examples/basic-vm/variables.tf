variable "proxmox_endpoint" {
  description = "Proxmox API endpoint, for example https://<host>:8006/. No default: the module never guesses where a hypervisor is."
  type        = string
}

variable "proxmox_api_token" {
  description = "API token as user@realm!tokenid=secret. Set TF_VAR_proxmox_api_token; never in a file."
  type        = string
  sensitive   = true
}

variable "proxmox_insecure" {
  description = "Skip TLS verification. true only for a private CA on a lab host, and never on a host you do not own."
  type        = bool
  default     = false
}

variable "node" {
  description = "The Proxmox node to place the guests on."
  type        = string
  default     = "pve-example"
}

variable "template_vm_id" {
  description = "An existing cloud-init template to clone."
  type        = number
  default     = 9000
}

variable "datastore" {
  description = "Datastore for disks and the cloud-init drive."
  type        = string
  default     = "local-lvm"
}

variable "bridge" {
  description = "Bridge or SDN VNet to attach the guest to."
  type        = string
  default     = "vmbr0"
}

variable "gateway" {
  description = "Default gateway for the guest."
  type        = string
  default     = "192.0.2.1"
}

variable "ssh_public_keys" {
  description = "Public keys for the cloud-init user. The identity gate refuses key material in a file, so pass these as TF_VAR_ssh_public_keys or add them to a gitignored tfvars file."
  type        = list(string)
  default     = []
}

variable "on_boot" {
  description = <<-EOT
    Start the guests when the hypervisor starts. True is the module's default and the right answer
    for anything a person depends on.
    Set it false for a guest that exists to be measured: a box that reappears after a host reboot
    invites somebody to start using it, and a disposable guest on a shared node should not be able
    to outlive the decision that made it.
    EOT
  type        = bool
  default     = true
}

variable "instances" {
  description = "The guests to create. The default is one documentation-range address so the example plans without editing anything."
  type = map(object({
    vm_id        = number
    cores        = number
    memory_mb    = number
    disk_gb      = number
    ipv4_address = string
    tags         = optional(list(string), [])
    started      = optional(bool, true)
  }))

  default = {
    edge-01 = {
      vm_id        = 231
      cores        = 2
      memory_mb    = 2048
      disk_gb      = 20
      ipv4_address = "192.0.2.21/24"
      tags         = ["edge"]
    }
  }
}
