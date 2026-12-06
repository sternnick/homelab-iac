#!/usr/bin/env bash
# Converge, then converge again, then verify - on a disposable Ubuntu with a real init system.
#
# The second run is the assertion that matters most in configuration management: a role that keeps
# reporting changes is a role whose desired state is not, in fact, described. `changed=0` on the
# second pass is the only thing that proves it.
#
# Why not molecule: molecule 26.12.0's generated docker scenario is a placeholder skeleton
# (`TODO: Developer must implement`, `assert: that: true`, `--inventory=/path/to/inventory.yml`).
# Vendoring an unverified skeleton and iterating it through CI would hide more than it proves; this
# is sixty readable lines whose every step is visible.
set -euo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
repo="$(cd "${here}/../.." && pwd)"
image="homelab-iac/ansible-test:1"
container="homelab-iac-test-$$"

log() { printf '\n=== %s ===\n' "$*"; }

log "build the disposable instance"
docker build --quiet --tag "${image}" "${here}" >/dev/null

log "start it"
docker run --detach --name "${container}" \
    --privileged --cgroupns=host \
    --tmpfs /run --tmpfs /tmp \
    --volume /sys/fs/cgroup:/sys/fs/cgroup:rw \
    "${image}" >/dev/null
trap 'docker rm --force "${container}" >/dev/null 2>&1 || true' EXIT

state=""
for _ in $(seq 1 40); do
    state="$(docker exec "${container}" systemctl is-system-running 2>/dev/null || true)"
    case "${state}" in running|degraded) break ;; esac
    sleep 1
done
printf 'systemd state: %s\n' "${state}"
case "${state}" in running|degraded) ;; *) echo "the instance did not reach a usable systemd state" >&2; exit 1 ;; esac

log "provision the controller inside it (no assumption about the host's Python)"
docker exec "${container}" bash -c 'python3 -m venv /opt/ansible && /opt/ansible/bin/pip --quiet install "ansible-core==2.18.6"'

log "copy the playbook tree in"
docker cp "${repo}/ansible" "${container}:/work"

log "install the collections"
docker exec --workdir /work "${container}" /opt/ansible/bin/ansible-galaxy collection install --requirements-file requirements.yml >/dev/null

# A key is generated here, not committed: the repository's identity gate refuses key material in a
# file, and the role is supposed to install whatever the operator supplies.
log "generate the operator key and the test variables"
docker exec "${container}" bash -c 'ssh-keygen -q -t ed25519 -N "" -f /root/testkey'
# An explicit vars file, passed with -e, rather than group_vars: with an implicit inventory
# (`-i localhost,`) the directory Ansible searches for group_vars is not the one you think it is,
# and the first version of this harness silently converged with an empty allow list - which the
# role's own guard then refused, in a log that looked like a role bug. Extra vars are explicit in
# the command line and in the log, which is the property that matters here.
docker exec "${container}" bash -c 'printf "base_admin_ssh_keys:\n  - %s\nbase_admin_sources:\n  - 192.0.2.0/24\nbase_manage_firewall: true\n# A container is not a host: nested dockerd cannot be relied on here, so the instance says so\n# rather than letting the role claim it started a daemon. The manual check runs it on a real guest.\ndocker_manage_service: false\n" "$(cat /root/testkey.pub)" > /work/tests/vars.test.yml'

log "converge (run 1)"
docker exec --workdir /work "${container}" /opt/ansible/bin/ansible-playbook -i localhost, -c local -e @tests/vars.test.yml playbooks/site.yml --diff

log "converge (run 2) - every task must report ok, none changed"
second="$(docker exec --workdir /work "${container}" /opt/ansible/bin/ansible-playbook -i localhost, -c local -e @tests/vars.test.yml playbooks/site.yml)"
printf '%s\n' "${second}" | tail -5
if ! printf '%s\n' "${second}" | grep -Eq 'changed=0[^0-9].*failed=0'; then
    printf '%s\n' "${second}" >&2
    echo "NOT IDEMPOTENT: the second run reported a change. A role that keeps changing has not described its desired state." >&2
    exit 1
fi

log "the firewall guard refuses an empty allow list"
# The empty list goes in as extra vars: they outrank task vars, so this is the only way to make the
# play's own inputs disagree with the ones the harness supplied.
docker exec --workdir /work "${container}" /opt/ansible/bin/ansible-playbook -i localhost, -c local \
    -e '{"base_admin_sources": [], "base_manage_firewall": true}' tests/guard.yml

log "verify"
docker exec --workdir /work "${container}" /opt/ansible/bin/ansible-playbook -i localhost, -c local tests/verify.yml

log "all checks passed"
