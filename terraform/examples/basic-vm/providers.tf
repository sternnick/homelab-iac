# The provider is configured from variables with no defaults, so nothing in this repository can
# point at a real hypervisor by accident. A token scope that is enough to plan is VM.Audit; a
# scope that is enough to apply is not something this repository asks you for.
provider "proxmox" {
  endpoint  = var.proxmox_endpoint
  api_token = var.proxmox_api_token
  insecure  = var.proxmox_insecure
}
