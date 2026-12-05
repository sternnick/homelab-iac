# The example's view. A parent module can only see a child's outputs, so these assertions are the
# consumer's: the shape a later stage (an Ansible inventory, a second module) actually receives.
# The module's internal behaviour is asserted beside the module, where the resources are visible.
#
# The provider variables are set to documentation values here, which is the point of the example:
# a plan needs somewhere to point, and this one points at a name that cannot resolve.

mock_provider "proxmox" {
  mock_resource "proxmox_virtual_environment_vm" {
    defaults = {
      id             = "231"
      ipv4_addresses = [["192.0.2.21/24"]]
    }
  }
}

variables {
  proxmox_endpoint  = "https://pve.example.invalid:8006/"
  proxmox_api_token = "test@pam!ci=not-a-secret"
}

run "the_example_exposes_what_a_consumer_needs" {
  command = plan

  assert {
    condition     = module.vm.vm_ids["edge-01"] == 231
    error_message = "The consumer needs the ID, keyed by instance name."
  }

  assert {
    condition     = contains(keys(module.vm.vms), "edge-01")
    error_message = "The output map must carry one entry per instance."
  }

  assert {
    condition     = module.vm.vms["edge-01"].name == "edge-01"
    error_message = "The output must name the guest as the input key named it."
  }
}
