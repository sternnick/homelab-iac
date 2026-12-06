# Addresses are from the documentation range on purpose. The repository's identity gate refuses
# anything that looks like a real host, so this file cannot be copied onto a live network by
# accident - and the plan it produces is the same shape either way.
#
# The endpoint and the API token are NOT here. They are TF_VAR_proxmox_endpoint and
# TF_VAR_proxmox_api_token, because a credential in a committed file is a credential in a log.

node           = "pve-example"
template_vm_id = 9000
bridge         = "vmbr0"
gateway        = "192.0.2.1"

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

# Leave this alone for anything that matters. It exists for the other case: a guest that is there to
# be measured, on a node other people use, should not be able to come back on its own after a host
# reboot. A disposable guest that reappears is a disposable guest somebody starts relying on.
# on_boot = false
