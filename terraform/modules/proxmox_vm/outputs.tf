output "vms" {
  description = "One entry per instance, keyed by name. Addresses come back from the guest agent, not from the input."
  value = {
    for name, vm in proxmox_virtual_environment_vm.this : name => {
      vm_id          = vm.vm_id
      name           = vm.name
      ipv4_addresses = vm.ipv4_addresses
      # Two more keys, added for one reason: a constraint that is set on the way in and never read
      # back is a constraint nobody can show held afterwards. `on_boot` and `tags` are what an
      # operator writes down as "this guest is disposable", and a runbook should not have to trust
      # the tfvars file for it when the state already knows.
      on_boot = vm.on_boot
      tags    = vm.tags
    }
  }
}

output "vm_ids" {
  description = "The IDs actually created, in a shape Ansible or a later module can consume directly."
  value       = { for name, vm in proxmox_virtual_environment_vm.this : name => vm.vm_id }
}
