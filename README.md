# homelab-iac

Terraform provisions one Proxmox guest. Ansible turns a fresh Ubuntu server into a hardened Docker
host running an edge stack. A lab sample, not a production system.

The point of publishing it is not the code, which is short. It is that every claim here can be
re-run by a stranger: the gates and the commands are in the tree, and the claims that would need a
live host are named as out of scope rather than left for a reader to assume.

## Status

Built in day-blocks, one pull request each, each reviewed before the next begins. The State column
names the pull request that landed a block, so it can never read `in this PR` from `main` - a column
whose answer stays "in this PR" forever would make this the one table in the repository that
describes a pull request instead of the code, and on `main` it did exactly that for four blocks.
Rows stay `not yet` until their own PR lands. The row for a block that has just merged is rewritten
to `merged in #N` by the *next* block's PR - the first commit in which that statement can be true -
which is why one row below the newest is always the odd one out.

| Block | What lands | State |
|---|---|---|
| 1 | MIT licence, this README, the identity gate and its self-test, gitleaks, CI | merged in #1 |
| 2 | `terraform/modules/proxmox_vm`, an example, `tofu fmt`/`validate`, `tflint`, mock tests | merged in #2 |
| 3 | Ansible `base` and `docker` roles, a disposable-instance test that proves idempotence | merged in #3 |
| 4 | Ansible `edge` and `fail2ban` roles, rendered-compose validation | merged in #4 |
| 5 | Evidence table, scope statement, verify runbook | merged in #5 |
| 6 | One dated manual run on a disposable guest, and the portfolio link | portfolio link merged in portfolio_private#218; live run out of scope by decision (sample is CI-proven only) |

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
| behaviour (9 cases) | `tofu test` with `mock_provider`: the map expands one guest per entry, every input reaches the resource, four validations refuse the values they exist for (reserved VM ID, address without a prefix length, undersized memory, a key that is not a key), and two cases assert that a variable the example accepts is actually handed to the module - one for `on_boot = false`, one that the default still boots |

The tests prove the module's logic, and no more: they cannot prove a Proxmox host accepts the
request, because that needs a host. `docs/VERIFY.md` (block 5) carries the dated manual check on a
disposable guest. **No plan runs in CI**, because a plan is an action against somebody's hypervisor.

Two lock files are committed, one per directory `tofu init` runs in - the module (its tests make it
a root) and the example. A version range without a lock file is a promise the next `init` can
silently break.

## Ansible: four roles, one disposable instance

`ansible/playbooks/site.yml` turns a fresh Ubuntu 24.04 host into a hardened Docker host running an
edge stack. The order is a claim, not a preference: accounts and SSH first, because everything after
them assumes there is still a way in; the container runtime before the stack that needs it; and the
stack before fail2ban, because the jail reads a file the stack writes.

The harness is `ansible/tests/run.sh`: it builds a disposable Ubuntu pinned by digest, starts it with
systemd as PID 1, converges the playbook, **converges it again and requires `changed=0`**, runs two
negative tests, and then reads the machine. No molecule: its generated docker scenario is a
placeholder skeleton (`assert: that: true`), and a skeleton iterated through CI hides more than it
shows. Sixty readable lines whose every step is visible is the alternative that was taken.

| Role | What it does | What CI proves | What CI does not prove |
|---|---|---|---|
| `base` | an admin account, an sshd drop-in, ufw, unattended-upgrades, a journald cap | that the config is *in force*: `sshd -T` agrees with the drop-in, `ufw status verbose` is active and shows the permitted source, `visudo -cf` passes, and the second run changes nothing | that anybody could still log in after the firewall went up; that is what the empty-source guard is for |
| `docker` | the CE repository by signed key digest, `daemon.json`, the daemon enabled | that the repo file exists and `daemon.json` parses with the log caps, `live-restore` and `no-new-privileges` set | that a daemon started: the instance sets `docker_manage_service: false`, because nested dockerd needs a cgroup tree and a backing filesystem a container does not reliably have |
| `edge` | renders upstream's Pangolin + Gerbil + Traefik compose layout with every image pinned by digest | that the bytes are right: the render parses as YAML, three services, every ref carries `@sha256:` and no tag, the modes are 0640 and 0600, and the runner's own `docker compose config --quiet` accepts the file the role installed | **that any of it runs.** No image is pulled, no container starts, no certificate is issued, nothing listens. `edge_manage_services: false` in CI |
| `fail2ban` | two jails: sshd, and Traefik's access log | that the server is running and *lists* both jails, that each jail answers `fail2ban-client status <name>`, and that `fail2ban-client -t` parses the whole configuration | **that a ban happens.** CI sets `fail2ban_banaction: dummy`, because a nested container has no dependable netfilter; a real host uses `iptables-multiport` |

Two things in `edge` are decisions rather than defaults, and both are tested:

- **The digest, not the tag.** `docs.pangolin.net`'s own example says `:latest`. A tag is a name
  somebody else can move, so `up` on Tuesday would not be Monday's deployment, and the rollback that
  worked yesterday pulls something different today. The refs here carry no registry host either,
  which is both where upstream publishes these images and what this repository's identity gate
  allows; the version each digest belongs to is written in the comment above it. Current pins, read
  from the registry on 2026-12-06: `fosrl/pangolin` 1.27.2, `fosrl/gerbil` 1.6.0, `traefik` v3.7.20
  - the Traefik release that closed the December 2026 CVEs, and the Pangolin the live edge runs. The
  tag list has to be read with a semantic-version comparison: sorted as strings, `1.9.4` comes after
  `1.27.2`, which is exactly how this file first pinned a year-old build.
- **A placeholder secret cannot bring a host up.** The role ships `edge_server_secret` as the same
  string the published guide tells you to replace. `edge_manage_services: true` with that value still
  in place is a refusal, on the first task, before a directory is created - and
  `ansible/tests/guard-edge.yml` forces the refusal to happen and asserts *why* it happened. The
  other negative test, `ansible/tests/guard.yml`, does the same for the firewall's empty-source lockout.

The render tracks Pangolin 1.27's installer layout, read from the `1.27.2` tag rather than from the
manual-install page (which still shows the older file). The 1.27 additions that are reflected, and
the ones that are not, are named rather than left to be discovered:

| 1.27 change | Here |
|---|---|
| optional `traefik.config_token`, mirrored as a bearer header on the Traefik HTTP provider | supported via `edge_traefik_config_token`, empty by default. Both files render from the one value, and `verify.yml` asserts the pair agrees - a token without its header is a Traefik that polls a 401 for ever |
| `deploy.resources.limits.memory: 2g` on the control plane | reflected, as `edge_pangolin_memory_limit` and `edge_pangolin_memory_reservation` |
| Traefik log rotation caps (`maxSize`, `maxBackups`, `maxAge`, `compress`) | reflected; they matter to the jail, which reopens a rotated file because its backend is `polling` |
| HTTP/3 (`443/udp` plus `entryPoints.websecure.http3`) | **not enabled**, and listed under "What this is not" |
| `caServer` named explicitly in the ACME resolver | **deliberately omitted**: Traefik uses the production authority anyway, and this file need not name a live endpoint |

```sh
cd ansible && yamllint -c .yamllint . && ansible-lint playbooks roles tests
bash ansible/tests/run.sh                                   # needs Docker on the machine running it
docker compose -f ansible/tests/.rendered/docker-compose.yml config --quiet   # what the job's last step runs
```

The lint runs from inside `ansible/`, because `roles_path = roles` in `ansible.cfg` resolves against
the working directory - the same way the harness invokes the playbook.

## Verification: what proves what

Every claim in this README has a row in [`docs/VERIFY.md`](docs/VERIFY.md): the check that
establishes it, the job and stage it runs in, and the command that reproduces it. The same file
carries the scope statement - the list of things a reader might reasonably assume and would be
wrong to - and the line that states, rather than defers, that no live run is part of this sample.

Two properties of that table are worth knowing before trusting it. It is maintained by hand, not
generated, so a claim whose stage disappears is a row somebody has to fix; and it names stages that
exist rather than describing intent, which is why the `ansible` rows cite harness labels verbatim
(`converge (run 2) - every task must report ok, none changed`) rather than "the idempotence test".

## What this is not

- Not a production system, and not a claim to have operated one.
- No `apply` against a live estate, and no Terraform state or remote backend in this repository.
- No DNS, no certificate issuance, no provisioned public host: the edge stack is rendered and
  validated, not deployed by CI.
- No blocked attacker, as of this block. The jails run and are listed by a live `fail2ban-client`,
  and the action they would take is `dummy` on a CI container. Block *that* is proven; block *the
  ban* is not, and `docs/VERIFY.md` says a live run is out of scope by decision rather than leaving
  an empty row for one that will not be filled.
- No HTTP/3 and no QUIC path: the 1.27 installer publishes `443/udp` and enables `http3`; this render
  does not, and says so here rather than leaving a missing port to be discovered.
- Nothing here is a runbook for somebody else's infrastructure. Every value is a placeholder on
  purpose, and the gate is what keeps it that way.

## Licence

MIT. See `LICENSE`.
