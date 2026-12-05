# Terraform: one module, one example

```
terraform/
├── modules/proxmox_vm/     the module: clone a cloud-init template into a guest
│   └── tests/              expansion, sizing and the four refusals, with a mocked provider
└── examples/basic-vm/      a root module that consumes it, and the consumer's view in tests/
```

The provider is [`bpg/proxmox`](https://registry.terraform.io/providers/bpg/proxmox/latest) behind a
version range in `versions.tf`. The exact build is pinned by the **lock file**, which is committed,
because a range without a lock file is a promise the next `init` can break.

There are two lock files, one per directory that `tofu init` runs in - the module (its tests make it
a root) and the example. That is not duplication for its own sake: each root resolves its own
provider set, and a lock file is only meaningful next to the root it belongs to.

## What the tests prove, and what they cannot

`tofu test` with `mock_provider` runs the module's logic without a hypervisor: the map expands one
guest per entry, every input reaches the resource, and each validation refuses the value it was
written to refuse. It cannot prove that a Proxmox host accepts the request, and it does not claim
to - that is the dated manual step in `docs/VERIFY.md`, on a disposable guest.

```sh
# from the repository root
tofu -chdir=terraform/modules/proxmox_vm init -backend=false && tofu -chdir=terraform/modules/proxmox_vm test
tofu -chdir=terraform/examples/basic-vm init -backend=false && tofu -chdir=terraform/examples/basic-vm validate
tflint --recursive
```

## What this does not do

- No `apply`, and no plan against a real host in CI. A plan is an action against somebody's
  hypervisor, so it happens in the manual block, with a read-only token, and is dated.
- No state, no backend, no workspace. The example's state is local and disposable.
- No template build, no VM ID allocation, no address allocation: each of those is an input, because
  a guess in any of them is a collision that surfaces weeks later.
