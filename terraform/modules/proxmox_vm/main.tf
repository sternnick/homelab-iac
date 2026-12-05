# One module, one job: clone a template into a guest, hand it cloud-init, and start it.
#
# What it deliberately does not do: build the template, choose a node for you, allocate VM IDs, or
# invent addresses. Each of those is a decision with a failure mode that surfaces weeks later, so
# each is an input.

resource "proxmox_virtual_environment_vm" "this" {
  for_each = var.instances

  name      = each.key
  node_name = var.node
  vm_id     = each.value.vm_id
  tags      = concat(var.tags, each.value.tags)
  on_boot   = var.on_boot
  started   = each.value.started

  # A linked clone keeps the template's base image shared, so a fleet of guests does not cost a
  # fleet of images. `full = false` is the difference between a clone and a copy.
  clone {
    vm_id        = var.template_vm_id
    full         = false
    datastore_id = var.datastore
  }

  cpu {
    cores = each.value.cores
    type  = "host"
  }

  memory {
    dedicated = each.value.memory_mb
  }

  disk {
    datastore_id = var.datastore
    interface    = "scsi0"
    size         = each.value.disk_gb
  }

  initialization {
    datastore_id = var.datastore

    ip_config {
      ipv4 {
        address = each.value.ipv4_address
        gateway = var.gateway
      }
    }

    dns {
      domain  = var.dns_domain
      servers = var.dns_servers
    }

    user_account {
      username = var.cloud_init_user
      keys     = var.ssh_public_keys
    }
  }

  network_device {
    bridge = var.bridge
    model  = "virtio"
  }

  # The guest agent is what makes "the VM is running" and "the VM is reachable" two different
  # facts, and it is how Ansible learns the address it did not have to guess.
  agent {
    enabled = true
  }
}
