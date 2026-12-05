# module `proxmox_vm`

Clones an existing cloud-init template into one or more guests, attaches them to a bridge, and
starts them. Placement, VM ID, sizing and address are inputs: the module invents none of them.

## Inputs

| Name | Type | Default | Description |
|---|---|---|---|
| `node` | `string` | - | Proxmox node the guests are placed on |
| `template_vm_id` | `number` | - | VM ID of an existing cloud-init template |
| `instances` | `map(object)` | - | Guests to create, keyed by name: `vm_id`, `cores`, `memory_mb`, `disk_gb`, `ipv4_address`, optional `tags`, `started` |
| `gateway` | `string` | - | Default gateway for cloud-init |
| `datastore` | `string` | `local-lvm` | Datastore for disks and the cloud-init drive |
| `bridge` | `string` | `vmbr0` | Bridge or SDN VNet |
| `dns_domain` | `string` | `example.internal` | Search domain |
| `dns_servers` | `list(string)` | `[]` | Resolvers |
| `cloud_init_user` | `string` | `deploy` | Account cloud-init creates |
| `ssh_public_keys` | `list(string)` | `[]` | Keys for that account; validated to begin with `ssh-` |
| `tags` | `list(string)` | `["iac"]` | Tags applied to every guest |
| `on_boot` | `bool` | `true` | Start with the host |

## Outputs

| Name | Description |
|---|---|
| `vms` | Per instance: `vm_id`, `name`, `ipv4_addresses` (from the guest agent, not from the input) |
| `vm_ids` | Per instance: the VM ID, in the shape a later consumer takes |

## Refusals

Each is a `validation` on `instances` or `ssh_public_keys`, and each has a test in `tests/`:

| Value | Why it is refused |
|---|---|
| `vm_id < 100` | Proxmox reserves those IDs; the collision surfaces as a failed clone, not a message about the ID |
| `ipv4_address` without a prefix length | produces a guest that can reach its gateway and nothing else |
| `memory_mb < 512`, `disk_gb < 8`, `cores` outside 1..64 | an undersized guest dies under a package manager |
| a key that does not begin with `ssh-` | the silent version of "no login works" |

## Why `full = false`

A linked clone shares the template's base image, so ten guests do not cost ten images. The cost is
that the template is a dependency: deleting it breaks the guests' backing store, which is why this
module never builds or deletes templates.
