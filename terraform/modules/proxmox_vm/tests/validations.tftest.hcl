# The module's own tests. Here the module IS the root, which matters twice:
#
#  * assertions can read the resources directly (`proxmox_virtual_environment_vm.this`), not just
#    the outputs a parent is allowed to see;
#  * `expect_failures` can name `var.instances`, because it is a checkable object in this root.
#    OpenTofu refuses `module.vm.var.instances` as a failure target, so a refusal test written in
#    the example's root would be asserting nothing.
#
# `mock_provider` substitutes the provider: no resource type is downloaded for the run, no API is
# called, and the whole file runs on every pull request.
#
# What this cannot prove, and does not claim to: that a Proxmox host accepts the request.

mock_provider "proxmox" {
  mock_resource "proxmox_virtual_environment_vm" {
    defaults = {
      id             = "231"
      ipv4_addresses = [["192.0.2.21/24"]]
    }
  }
}

variables {
  node           = "pve-example"
  template_vm_id = 9000
  gateway        = "192.0.2.1"
  dns_servers    = ["192.0.2.53"]
  instances = {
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

run "one_guest_per_instance" {
  command = plan

  assert {
    condition     = length(proxmox_virtual_environment_vm.this) == 1
    error_message = "The instance map must expand to exactly one guest per entry."
  }

  assert {
    condition     = proxmox_virtual_environment_vm.this["edge-01"].vm_id == 231
    error_message = "The VM ID from the instance map did not reach the resource."
  }

  assert {
    condition     = proxmox_virtual_environment_vm.this["edge-01"].name == "edge-01"
    error_message = "The map key must become the guest's name."
  }

  assert {
    condition     = proxmox_virtual_environment_vm.this["edge-01"].on_boot == true
    error_message = "on_boot defaults to true: a guest that stays down after a hypervisor reboot reads as a network fault, and is neither."
  }

  assert {
    condition     = proxmox_virtual_environment_vm.this["edge-01"].cpu[0].cores == 2
    error_message = "CPU sizing did not reach the guest."
  }

  assert {
    condition     = proxmox_virtual_environment_vm.this["edge-01"].memory[0].dedicated == 2048
    error_message = "Memory sizing did not reach the guest."
  }

  assert {
    condition     = proxmox_virtual_environment_vm.this["edge-01"].clone[0].full == false
    error_message = "A fleet of full copies is a fleet of images; this module clones linked."
  }

  assert {
    condition     = proxmox_virtual_environment_vm.this["edge-01"].clone[0].vm_id == 9000
    error_message = "The template ID is an input and must not be invented inside the module."
  }

  assert {
    condition     = proxmox_virtual_environment_vm.this["edge-01"].initialization[0].ip_config[0].ipv4[0].address == "192.0.2.21/24"
    error_message = "The address, including its prefix length, must reach cloud-init."
  }

  assert {
    condition     = proxmox_virtual_environment_vm.this["edge-01"].network_device[0].bridge == "vmbr0"
    error_message = "The bridge is an input; a hardcoded bridge is a wrong bridge on the next host."
  }

  assert {
    condition     = contains(proxmox_virtual_environment_vm.this["edge-01"].tags, "edge")
    error_message = "Per-instance tags must be merged with the module's own tags."
  }

  assert {
    condition     = contains(proxmox_virtual_environment_vm.this["edge-01"].tags, "iac")
    error_message = "The module's own tag must survive the merge."
  }

  # The two keys a disposable guest is identified by, seen from the output rather than the resource.
  # A runbook writes these down as evidence after an apply; an apply cannot inspect a resource
  # address, so if the output did not carry them the evidence would be unverifiable by design.
  assert {
    condition     = output.vms["edge-01"].on_boot == true
    error_message = "The vms output must report on_boot, or the runbook cannot show the constraint held."
  }

  assert {
    condition     = contains(output.vms["edge-01"].tags, "edge")
    error_message = "The vms output must report the merged tags, not just the ID and the address."
  }
}

run "two_instances_stay_distinct" {
  command = plan

  variables {
    instances = {
      edge-01 = {
        vm_id        = 231
        cores        = 2
        memory_mb    = 2048
        disk_gb      = 20
        ipv4_address = "192.0.2.21/24"
      }
      edge-02 = {
        vm_id        = 232
        cores        = 4
        memory_mb    = 4096
        disk_gb      = 40
        ipv4_address = "192.0.2.22/24"
      }
    }
  }

  assert {
    condition     = length(proxmox_virtual_environment_vm.this) == 2
    error_message = "for_each must not collapse two entries into one guest."
  }

  assert {
    condition     = proxmox_virtual_environment_vm.this["edge-02"].vm_id == 232
    error_message = "The second guest must keep its own identity."
  }

  assert {
    condition     = proxmox_virtual_environment_vm.this["edge-02"].memory[0].dedicated == 4096
    error_message = "Per-instance sizing must not be shared between guests."
  }
}

run "refuses_a_reserved_vm_id" {
  command = plan

  variables {
    instances = {
      bad = {
        vm_id        = 99
        cores        = 1
        memory_mb    = 512
        disk_gb      = 8
        ipv4_address = "192.0.2.30/24"
      }
    }
  }

  expect_failures = [var.instances]
}

run "refuses_an_address_without_a_prefix_length" {
  command = plan

  variables {
    instances = {
      bad = {
        vm_id        = 233
        cores        = 1
        memory_mb    = 512
        disk_gb      = 8
        ipv4_address = "192.0.2.30"
      }
    }
  }

  expect_failures = [var.instances]
}

run "refuses_undersized_memory" {
  command = plan

  variables {
    instances = {
      bad = {
        vm_id        = 234
        cores        = 1
        memory_mb    = 256
        disk_gb      = 8
        ipv4_address = "192.0.2.31/24"
      }
    }
  }

  expect_failures = [var.instances]
}

run "refuses_a_key_that_is_not_a_public_key" {
  command = plan

  variables {
    ssh_public_keys = ["not-a-key"]
  }

  expect_failures = [var.ssh_public_keys]
}
