output "vms" {
  description = "One entry per instance, keyed by name. Addresses come back from the guest agent, not from the input."
  value = {
    for name, vm in proxmox_virtual_environment_vm.this : name => {
      vm_id          = vm.vm_id
      name           = vm.name
      ipv4_addresses = vm.ipv4_addresses
    }
  }
}

output "vm_ids" {
  description = "The IDs actually created, in a shape Ansible or a later module can consume directly."
  value       = { for name, vm in proxmox_virtual_environment_vm.this : name => vm.vm_id }
}
