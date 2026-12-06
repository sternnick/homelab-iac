# homelab-iac

Terraform provisions one Proxmox guest. Ansible turns a fresh Ubuntu server into a hardened Docker
host running an edge stack. A lab sample, not a production system.

The point of publishing it is not the code, which is short. It is that every claim here can be
re-run by a stranger: the gates, the commands, and the one dated manual run are all in the tree.

## Status

Built in day-blocks, one pull request each, each reviewed before the next begins. This table is the
truth about what exists today; a later block's row stays `not yet` until its own PR lands.

| Block | What lands | State |
|---|---|---|
| 1 | MIT licence, this README, the identity gate and its self-test, gitleaks, CI | in this PR |
| 2 | `terraform/modules/proxmox_vm`, an example, `tofu fmt`/`validate`, `tflint`, mock tests | in this PR |
| 3 | Ansible `base` and `docker` roles, a disposable-instance test that proves idempotence | in this PR |
| 4 | Ansible `edge` and `fail2ban` roles, rendered-compose validation | not yet |
| 5 | Evidence table, scope statement, verify runbook | not yet |
| 6 | One dated manual run on a disposable guest, and the portfolio link | not yet |

## Why the gate comes before the code

Every repository that documents a real machine eventually leaks the machine, and the leak is almost
never a password. It is the LAN address inside a procedure, which makes the procedure useless on
anybody else's network, or the domain name that turns a generic example into a map of one particular
estate. Neither is a secret. A secret scanner does not see it, and a reviewer does not see it either,
because both read as ordinary text.

So the first block of this repository is a check that fails the build when host identity appears in
any file. It is shape-based first: an address looks like an address, a domain looks like a domain, key
material looks like key material. That half needs no knowledge of whose estate this is, which is what
makes it portable.

The second half is a literal deny list, and it is deliberately *not* in the repository. The names that
cannot be guessed from a shape - the domain somebody owns, the names of their machines - arrive from a
repository secret in CI, or from a gitignored local file during development. A committed deny list
would be a map of exactly the things it forbids.

## What the gate refuses

| Class | Examples it catches | What it accepts |
|---|---|---|
| Addresses | private, carrier-grade and public IPv4; any IPv6 prefix; MAC addresses | the documentation ranges, loopback, `0.0.0.0` |
| Domains | any host it does not recognise as a citation | upstream project docs, `example.com`-class names, `*.invalid`, `*.test` |
| Mail | any address that is not a placeholder | `someone@example.com`, and `git@github.com` in a clone URL |
| Key material | SSH public key blobs, private-key headers, WireGuard-shaped keys | nothing: there is no reason for key material in a sample |
| Host names | role-shaped machine names, hypervisor and container-host names | prose that merely contains a hyphen |

One file is not read at all, and the run says so: a generated dependency lock file
(`.terraform.lock.hcl`). Its `h1:` hashes are 43 base64 characters and a padding `=`, which is
exactly the shape of a WireGuard key, and every byte of it is provider metadata rather than prose.
The skip is by **exact basename**, it is counted and printed on every run, and no file a person
wrote can reach it.

Two design rules are worth naming, because both were bought with a failure:

- **The self-test calls the same function the scan calls.** A test that asks the patterns whether they
  can see a planted value, while the scan also applies exemptions, proves nothing about the scan.
- **An unevaluated input is never a pass.** A file that is not UTF-8 text, an allowlist entry naming a
  path that does not exist, a git listing that fails: each exits `2` and says `NOT EVALUATED`.

Findings are printed masked (`192.168.x.x`, `<redacted-key-material>`), because a gate that prints the
value it caught republishes it in every log, every PR and every screenshot of a red build.

## Use it

```sh
python3 scripts/check-literals.py --self-test   # prove each rule fires, and that clean text passes
python3 scripts/check-literals.py --all         # scan the tree, including untracked files
python3 scripts/check-literals.py               # scan tracked files only
```

To add a local deny list, copy the example and fill it in; the file is gitignored:

```sh
cp config/literals.local.txt.example config/literals.local.txt
```

In CI the same list is supplied through the `ESTATE_LITERALS` repository secret. When the secret is
absent the run still checks shapes, and it says `deny-list: NOT CONFIGURED ... This is a SKIP, not a
pass` rather than implying a coverage it does not have.

`gitleaks` runs beside it, pinned to a release and verified against its published checksum, over both
the working tree and the full history. The two tools answer different questions: `gitleaks` looks for
credentials, this gate looks for identity, and neither is a substitute for the other.

## Terraform: one module, one example

`terraform/modules/proxmox_vm` clones an existing cloud-init template into one guest per entry in a
map, attaches it to a bridge, and starts it. Placement, VM ID, sizing and address are **inputs**:
the module invents none of them, because a guess in any of those is a collision that surfaces weeks
later as "the box cannot reach anything".

```sh
tofu -chdir=terraform/modules/proxmox_vm init -backend=false && tofu -chdir=terraform/modules/proxmox_vm test
tofu -chdir=terraform/examples/basic-vm  init -backend=false && tofu -chdir=terraform/examples/basic-vm validate
tflint --recursive
```

| Checked in CI | How |
|---|---|
| formatting | `tofu fmt -recursive -check` |
| schema | `tofu init -backend=false` then `tofu validate`, in the module and in the example |
| static analysis | `tflint`, ruleset pinned, `terraform_documented_variables`/`_outputs` on |
| behaviour (7 cases) | `tofu test` with `mock_provider`: the map expands one guest per entry, every input reaches the resource, and four validations refuse the values they exist for (reserved VM ID, address without a prefix length, undersized memory, a key that is not a key) |

The tests prove the module's logic, and no more: they cannot prove a Proxmox host accepts the
request, because that needs a host. `docs/VERIFY.md` (block 5) carries the dated manual check on a
disposable guest. **No plan runs in CI**, because a plan is an action against somebody's hypervisor.

Two lock files are committed, one per directory `tofu init` runs in - the module (its tests make it
a root) and the example. A version range without a lock file is a promise the next `init` can
silently break.

## What this is not
- Not a production system, and not a claim to have operated one.
- No `apply` against a live estate, and no Terraform state or remote backend in this repository.
- No DNS, no certificate issuance, no provisioned public host: the edge stack is rendered and
  validated, not deployed by CI.
- Nothing here is a runbook for somebody else's infrastructure. Every value is a placeholder on
  purpose, and the gate is what keeps it that way.

## Licence

MIT. See `LICENSE`.
