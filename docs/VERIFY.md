# Verification

This repository makes claims in prose. This file is the index of them: which check establishes each
one, where that check runs, and - the part that matters more - what no check here establishes at all.

Three rules keep it honest:

1. **Every row names a stage that exists.** A row cites a job in `.github/workflows/ci.yml` or a
   stage label in `ansible/tests/run.sh`. If the stage is removed, the row is wrong, and the row is
   what a reader trusts, so it is fixed in the same commit that removes the stage.
2. **A claim with no row is deleted from the README, not softened.** "Mostly works" is not a claim
   this repository makes.
3. **Numbers are counted from the files, and the counting command is given.** `9 cases`, `27 cases`
   and `15 assert tasks` below are not estimates; each row shows how to arrive at the number, and
   each was recounted on the day this file last changed.

## Reproduce every automated check

Nothing below needs a host, a credential, or a network connection to your own estate. Two commands
need software installed (`gitleaks`, `docker`); the rest are offline.

```sh
python3 scripts/check-literals.py --self-test          # the gate's own rules, 27 cases
python3 scripts/check-literals.py --all               # the scan, tracked + untracked

gitleaks dir . --config .gitleaks.toml --redact --verbose
gitleaks git . --config .gitleaks.toml --redact --verbose --log-opts="--all"

tofu -chdir=terraform/modules/proxmox_vm init -backend=false && \
tofu -chdir=terraform/modules/proxmox_vm validate && \
tofu -chdir=terraform/modules/proxmox_vm test
tofu -chdir=terraform/examples/basic-vm init -backend=false && \
tofu -chdir=terraform/examples/basic-vm validate && \
tofu -chdir=terraform/examples/basic-vm test
tofu fmt -check -recursive terraform
tflint --recursive

cd ansible
yamllint -c .yamllint .
ansible-lint playbooks roles tests          # profile: production, from .ansible-lint
ansible-playbook -i localhost, -c local playbooks/site.yml --syntax-check
cd .. && bash ansible/tests/run.sh          # needs Docker on the machine running it
docker compose -f ansible/tests/.rendered/docker-compose.yml config --quiet
```

`ansible-lint` and `yamllint` run from inside `ansible/` because `roles_path = roles` in
`ansible.cfg` is resolved against the working directory. That is also how the harness invokes the
playbook, so lint and runtime read the same tree.

## Where each check runs

| Job (`ci.yml`) | Step | What it is |
|---|---|---|
| `sanitize` | `Identity gate - self-test` | 27 assertions about the gate's own rules, through the same function the scan uses |
| `sanitize` | `Identity gate - scan tracked and untracked files` | shape rules over the tree; the deny list comes from the `ESTATE_LITERALS` secret, and its absence prints `SKIP, not a pass` |
| `sanitize` | `Secret scan - working tree` / `- full history` | gitleaks 8.30.1, pinned and checksum-verified, two scopes |
| `terraform` | `Formatting`, `Module - init, validate, test`, `Example - init, validate, test`, `tflint` | schema, behaviour under `mock_provider`, and static analysis |
| `ansible` | `yamllint`, `ansible-lint`, `Syntax check` | style and parse, before anything executes |
| `ansible` | `Converge, converge again, then verify on a disposable container` | the claim-bearing stages of `tests/run.sh`: see below |
| `ansible` | `Validate the rendered compose file` | `docker compose config --quiet` on the file the role installed, on the runner |

The harness prints thirteen stage labels; five of them are setup (`provision the controller`, `copy
the playbook tree in`, `install the collections`, `generate the operator key`, `all checks passed`).
These are the eight that establish a claim, in the order they run:

| Stage label | What it establishes |
|---|---|
| `build the disposable instance` | an Ubuntu 24.04 pinned by digest, with systemd |
| `start it` | the instance reaches `running` or `degraded` under systemd |
| `converge (run 1)` | the playbook applies from nothing |
| `converge (run 2) - every task must report ok, none changed` | **`changed=0`**: every role describes its desired state rather than repeatedly moving toward it |
| `the firewall guard refuses an empty allow list` | the refusal fires, and `rescue` asserts the message is the lockout guard |
| `the edge guard refuses to start a stack on the published placeholder secret` | the refusal fires, and `rescue` asserts it names the placeholder |
| `take the rendered compose file out for the job to validate` | the render exists, contains a digest, and leaves the container as an artifact |
| `verify` | 15 assert tasks reading the machine's state |

## Claims, and the evidence for each

| Claim | Evidence | Automated | Reproduce |
|---|---|---|---|
| No host identity in the tree | `sanitize` / identity gate scan, 0 findings | yes | `python3 scripts/check-literals.py --all` |
| The gate's own rules work | `sanitize` / self-test, 27 cases | yes | `--self-test` |
| No credential in the tree or the history | `sanitize` / both gitleaks steps | yes | the two `gitleaks` commands above |
| The Terraform module expands one guest per map entry, and every input reaches the resource | `terraform` / `Module - ... test`, run `one_guest_per_instance` | yes | `tofu test` in the module |
| Two entries stay distinct | run `two_instances_stay_distinct` | yes | same |
| Four inputs are refused: reserved VM ID, address without prefix length, undersized memory, a non-key | runs `refuses_a_reserved_vm_id`, `refuses_an_address_without_a_prefix_length`, `refuses_undersized_memory`, `refuses_a_key_that_is_not_a_public_key` | yes | same; count with `grep -c '^run ' terraform/modules/proxmox_vm/tests/validations.tftest.hcl` -> 6, plus 3 in the example = 9 |
| A variable the example accepts reaches the module, and the default is unchanged | example runs `on_boot_reaches_the_guest`, `the_default_still_boots` | yes | `tofu test` in the example. The pair is mutation-tested: delete `on_boot = var.on_boot` from the module block and the first run fails with "The example took an on_boot and did not pass it to the module" |
| The module is formatted, valid, and passes `tflint` | `terraform` / `Formatting`, `init`+`validate`, `tflint` | yes | commands above |
| A fresh host converges to the hardened state, and a second run changes nothing | `ansible` / harness stages `converge (run 1)` and `converge (run 2)` | yes | `bash ansible/tests/run.sh`, read the two `PLAY RECAP` lines |
| sshd's effective configuration is the hardened one | `verify` / `sshd -T` assert | yes | `sshd -T` |
| The firewall is active and permits the configured source | `verify` / `ufw status verbose` assert | yes | `ufw status verbose` |
| The sudoers fragment and the journal cap are in force | `verify` / `visudo -cf`, journald assert | yes | commands in the task names |
| `daemon.json` carries the log caps, `live-restore`, `no-new-privileges` | `verify` / parsed-JSON assert | yes | `python3 -m json.tool /etc/docker/daemon.json` |
| Every edge image is pinned by digest, with no tag and no registry host | `verify` / "the compose file is the render" assert; `ansible` / compose validation step | yes | read `/opt/pangolin/docker-compose.yml` |
| The edge compose file the role installed parses under the real parser | `ansible` / `Validate the rendered compose file` | yes | `docker compose config --quiet` |
| `config.yml` is mode 0600 and carries the values the role claims | `verify` / mode + parsed-YAML assert | yes | `stat -c %a` and `python3 -c 'import yaml...'` |
| Traefik writes its access log where the mount maps it, and the jail reads that path | `verify` / "writer and reader" assert, derived from the render and the jail drop-in | yes | compare the two files by hand |
| A `traefik.config_token`, if set, is on both sides of the poll | `verify` / "both sides" assert | yes | render with a token and compare |
| fail2ban runs, lists both jails, and each answers by name | `verify` / jail asserts; also in-role in `roles/fail2ban` | yes | `fail2ban-client status`, `fail2ban-client status sshd` |
| The jail configuration parses under `fail2ban-client -t` | in-role parse task (both runs) | yes | `fail2ban-client -t` |
| The placeholder secret is refused when the stack would be started | `ansible` / guard stage, `rescue` asserts the message | yes | `tests/guard-edge.yml` with `edge_manage_services: true` |

## What no check here proves

This list is the scope statement. Each line is a thing a reader might reasonably assume from the
tables above, and would be wrong to.

- **That Terraform provisions anything.** No `apply`, no plan, no state, no provider API call. The
  module's behaviour is proven against `mock_provider`; a Proxmox host accepting the request is not
  tested here.
- **That the edge stack runs.** No image is pulled, no container starts, nothing listens, no port is
  opened. CI proves the *bytes* (pinned refs, valid compose, correct modes) and nothing about
  runtime behaviour.
- **That a certificate is issued**, that DNS resolves, or that a domain exists. All names are RFC
  2606 placeholders, and the ACME resolver is never exercised.
- **That fail2ban bans.** The jails are live and listed, and the action is `dummy`: it counts matches
  and drops nothing, because a nested container has no dependable netfilter.
- **That WireGuard tunnels traffic.** Gerbil generates its own key inside its container at first
  start; no key material exists in this tree, and no tunnel is established or tested.
- **HTTP/3 / QUIC.** Not enabled. The 1.27 installer publishes `443/udp` and enables `http3`; this
  render does neither, so the capability is absent rather than unverified.
- **That the Docker daemon runs.** `docker_manage_service: false` in the test instance; the role's
  package and configuration work is proven, the daemon is not.
- **That anyone could log in afterwards.** The base role's SSH hardening is asserted through
  `sshd -T`; an actual login against the hardened configuration is not attempted.
- **That this is operable.** No monitoring, no backup, no upgrade path, no incident. It is a sample.
- **That the README's status table is current.** It is edited by hand, in the PR that lands each
  block, and no check reads it. Its rows name pull requests so a reader can resolve the question in
  one command (`gh pr view N --json state,mergedAt`) instead of trusting prose - which is the whole
  reason this file exists.

## The manual run: procedure, and what it must not touch

One guest, created by `terraform/examples/basic-vm` on one approved node, destroyed at the end of the
same session. Nothing else on that node - not another guest, not a bridge, not a datastore, not a
firewall rule - is in scope, and a step that would change one is a step that stops the run.

**The inputs are never in this repository.** The endpoint, the node name, the template ID, the bridge,
the gateway, the address, the VM ID and the operator's public key are all identity. They arrive as
`TF_VAR_*` in the shell or from a tfvars file outside the checkout. The identity gate is the proof: a
run that pasted a real address into this file would fail CI, which is the intended outcome and the
reason the file is written this way.

```sh
# 0. inputs, in the shell, from wherever the operator keeps them - never in a committed file
export TF_VAR_proxmox_endpoint='https://<node>:8006/'
export TF_VAR_proxmox_api_token='<user>@<realm>!<tokenid>=<secret>'
export TF_VAR_node='<node>'
export TF_VAR_template_vm_id='<an existing cloud-init template>'
export TF_VAR_bridge='<bridge>'
export TF_VAR_gateway='<gateway>'
export TF_VAR_ssh_public_keys='["ssh-ed25519 <operator key>"]'

# 1. a free VM ID and a free address, established by reading, not by guessing
#    (a collision is the failure this step exists for, and `tofu` will not detect one for you)
timeout 30 curl -sk --header "Authorization: OVTOKEN ..." '<node>/api2/json/cluster/resources?type=vm' \
  | python3 -c "import json,sys; print(sorted(r['vmid'] for r in json.load(sys.stdin)['data]))"

# 2. plan, reviewed by a human, BEFORE anything exists
cd terraform/examples/basic-vm
timeout 300 tofu init -backend=false -input=false && timeout 300 tofu plan \
  -var="instances={throwaway-01={vm_id=<id>,cores=2,memory_mb=2048,disk_gb=8,ipv4_address=<ip>/24,tags=[\"throwaway\"]}}" \
  -var='on_boot=false'
#    ACCEPT ONLY IF the plan is exactly: 1 to create, 0 to change, 0 to destroy.
#    Any "change" or "destroy" against an existing resource is a STOP, not a detail.

# 3. apply, then read the constraints back from the output rather than from the tfvars
timeout 600 tofu apply ...same -var flags...
timeout 60 tofu output -json | python3 -c "...assert on_boot is false and throwaway is in tags..."

# 4. Ansible, twice, against that one guest (an inventory outside the checkout)
timeout 900 ansible-playbook -i <inventory> playbooks/site.yml -e @<vars file>
timeout 900 ansible-playbook -i <inventory> playbooks/site.yml -e @<vars file>   # must be changed=0
timeout 900 bash ansible/tests/verify.yml-style assertions                          # or: tests/verify.yml -i <inventory>

# 5. the stack, for the first time: edge_manage_services=true, and `docker compose ps` shows three
#    running containers. This is the row CI cannot fill.

# 6. one real ban, then its unban - see "How the ban is produced without endangering the session"

# 7. destroy, and keep the output
timeout 600 tofu destroy ...same -var flags...
```

### How the ban is produced without endangering the session

The sshd jail is the obvious target and the wrong one. A ban is applied to the **source address of the
auth failures**, so a demo against `sshd` on a guest you are logged into bans the address you are
connecting from, and the recovery from that is an out-of-band console on a host this run is not
allowed to touch. Worse: if the failures come from the guest itself, the address is often loopback,
and `ignoreip` covers loopback - so the run would report "no ban happened" about a jail working
exactly as configured.

So the ban is demonstrated on the **traefik jail**, which is also the more interesting proof, because
it is the jail that depends on the day-4 pairing of two files rendered by two roles:

```sh
# from inside the guest, against the dashboard's own 401 path, N > fail2ban_traefik_maxretry times
for i in $(seq 1 20); do curl -sk -o /dev/null -w '%{http_code}\n' https://<guest-address>/api/v1/auth/login; done

fail2ban-client status traefik                 # Currently banned: 1, and the address in the list
iptables -S f2b-traefik                        # the rule that is the ban, not a log line about one
curl -sk -m 5 https://<guest-address>/         # now it does not answer
fail2ban-client set traefik unbanip <address>  # explicit, so the unban is a step and not a timeout
curl -sk -m 5 -o /dev/null -w '%{http_code}\n' https://<guest-address>/   # answering again
```

What each line proves, and what it does not: the ban is real because a socket stops answering, and the
recovery is real because the same socket answers after one named command. It says nothing about
whether the filter would have caught a slower attacker - that is a `maxretry` and `findtime` judgement,
not a fact.

### What gets written into the table below

**Masked, always.** Node name, VM ID, address, bridge, template ID and the operator key are identity
or credentials, and the gate will fail the commit if they appear. The convention is the one the gate
prints: `192.0.2.x` for a real address, `<node>` for a host, `sha256:<first 12>...` for a digest, and
the ban/banless fact stated in words rather than as an IP. A record that cannot be published without
redacting it is a record that should have been written redacted.

Block 6 performed a single manual run on a disposable guest and recorded it here. Until then every
field below is empty on purpose, because a filled-in template would be a claim nobody made.

| Field | Value |
|---|---|
| Date (UTC) | *not yet performed* |
| Guest | *not yet performed* |
| Host OS / versions | *not yet performed* |
| `tofu plan` / `apply` result | *not yet performed* |
| First converge, `PLAY RECAP` | *not yet performed* |
| Second converge, `changed=` | *not yet performed* |
| Edge stack running (`docker compose ps`) | *not yet performed* |
| Certificate issued | *not yet performed* |
| A real ban (client blocked, then unbanned) | *not yet performed* |
| Removed afterwards | *not yet performed* |

## Last full run

Run **#24**, 2026-12-06, on `main` at `ed42888` (the merge of PR #6):
https://github.com/sternnick/homelab-iac/actions/runs/47662574986

That is the newest green run on the default branch, which is the run the claim table above describes.
It goes stale on every merge, so check it rather than trusting the number here:

```sh
gh run list --repo sternnick/homelab-iac --workflow ci --branch main --limit 1
```

`sanitize` pass 6 s - `terraform` pass 8 s - `ansible` pass 2 m 14 s

```
=== converge (run 1) ===
localhost : ok=44   changed=30   unreachable=0    failed=0    skipped=7    rescued=0    ignored=0
=== converge (run 2) - every task must report ok, none changed ===
localhost : ok=41   changed=0    unreachable=0    failed=0    skipped=6    rescued=0    ignored=0
=== the firewall guard refuses an empty allow list ===
localhost : ok=2    changed=0    unreachable=0    failed=0    skipped=0    rescued=1    ignored=0
=== the edge guard refuses to start a stack on the published placeholder secret ===
localhost : ok=2    changed=0    unreachable=0    failed=0    skipped=0    rescued=1    ignored=0
=== take the rendered compose file out for the job to validate ===
rendered compose: .../ansible/tests/.rendered/docker-compose.yml (99 lines)
=== verify ===
localhost : ok=32   changed=0    unreachable=0    failed=0    skipped=0    rescued=0    ignored=0
```

Job wall-clock is a property of the runner, not of the code: the same tree has taken 115 s, 134 s and
178 s in this job. The recaps above are what the stages assert, and those are stable.

The two `rescued=1` lines are successes, and they read like failures unless said otherwise: each
`rescue` block asserts *why* the role refused, so a refusal that fired for an unrelated reason still
reddens the stage.

`ok=32` in the `verify` stage counts tasks, not assertions; that stage contains 15 assert tasks
(`grep -c 'assert:' ansible/tests/verify.yml`) plus the reads they assert on.
