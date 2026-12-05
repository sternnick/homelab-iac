# The example root: one guest on a documentation-range address.

This module call is the whole example. Its purpose is the plan a reader can run, and the shape a
second stage consumes.

```sh
export TF_VAR_proxmox_endpoint="https://pve.example.invalid:8006/"
export TF_VAR_proxmox_api_token='readonly@pam!sample=not-a-secret'
tofu init
tofu validate
tofu plan -var-file=example.tfvars
```

A plan talks to a hypervisor. The commands above point at a name that cannot resolve, so the plan
fails at the connection - which is the honest outcome for a repository that must not touch anyone's
host. On a machine you own, point `TF_VAR_proxmox_endpoint` at it and use a token scoped to
`VM.Audit`; the plan needs nothing more. Nothing here applies anything.

`example.tfvars` carries the documentation-range address and sizing; the endpoint and the token are
deliberately **not** in a file - the identity gate refuses real ones, and a tfvars file is the wrong
place for a credential in any case.

## What is checked in CI

| Check | Command |
|---|---|
| formatting | `tofu fmt -recursive -check` |
| schema | `tofu init -backend=false` then `tofu validate` |
| static analysis | `tflint` |
| behaviour | `tofu test` with `mock_provider` (no hypervisor, no API) |

The lock file next to this README is committed: a version range without a lock file is a promise
the next `init` can silently break.
