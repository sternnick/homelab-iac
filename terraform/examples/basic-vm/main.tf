module "vm" {
  source = "../../modules/proxmox_vm"

  node            = var.node
  template_vm_id  = var.template_vm_id
  datastore       = var.datastore
  bridge          = var.bridge
  gateway         = var.gateway
  ssh_public_keys = var.ssh_public_keys
  on_boot         = var.on_boot
  instances       = var.instances
}

output "vms" {
  description = "What the module reported, keyed by instance name."
  value       = module.vm.vms
}

output "vm_ids" {
  description = "The VM IDs, ready for an Ansible inventory or a second module."
  value       = module.vm.vm_ids
}
