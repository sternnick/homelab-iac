#!/usr/bin/env python3
"""Gate: a public sample may not carry host identity.

Why this exists
---------------
A repository that documents a real machine eventually leaks the machine, and the leak is almost
never a password. It is the LAN address in a procedure that makes the document useless on anybody
else's network, or the domain name that turns a generic example into a map of one particular
estate. Neither is a secret, so a secret scanner cannot see it, and a reviewer does not see it
either: both read as ordinary text.

So the rule here is mechanical. The repository contains placeholders only, and this script fails
the build when identity appears in any file. It is shape-based first (an address looks like an
address) and never needs to know whose estate it is. A second, optional layer adds *literals* -
the names that are not guessable from a shape - and that list is supplied from outside the
repository: a gitignored local file, or a CI secret. The list itself is never committed, because a
deny-list of the things you must not name is a map of exactly those things.

Exit codes
  0  clean
  1  findings
  2  NOT EVALUATED - an input could not be read, or git could not answer. An unevaluated check is
     never a pass; this is the distinction between "nothing found" and "nothing looked".

Values are printed masked. A gate that prints the address it caught republishes it in every CI
log, in every PR, and in every screenshot of a failing build.
"""
from __future__ import annotations

import argparse
import pathlib
import re
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
ALLOW_FILE = ROOT / "scripts" / "literals-allow.txt"
LOCAL_LITERALS = ROOT / "config" / "literals.local.txt"
SELF = pathlib.Path(__file__).resolve()

# Files whose bytes are not text. They are counted and reported, never silently dropped: a scan
# that does not say how much it skipped invites the belief that it covered everything.
BINARY_SUFFIXES = {
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".avif", ".ico", ".bmp", ".pdf",
    ".woff", ".woff2", ".ttf", ".otf", ".zip", ".gz", ".tgz", ".bz2", ".xz",
    ".mp4", ".webm", ".mov", ".mp3", ".wav", ".so", ".a", ".o",
}

# Files a tool writes, where every byte is provider metadata and there is no prose surface. The
# dependency lock file is the only one: its `h1:` hashes are 43 base64 characters and a padding `=`,
# which is exactly the shape of a WireGuard key. Skipped by EXACT basename, counted, and printed -
# the narrowest exemption this gate has, and it cannot be reached by a file somebody wrote.
GENERATED_NAMES = {".terraform.lock.hcl"}

# Files that must never be tracked at all, whatever they contain.
FORBIDDEN_SUFFIXES = {".pem", ".key", ".p12", ".pfx", ".tfstate", ".kdbx", ".ppk"}
FORBIDDEN_NAMES = {"tfplan", "id_rsa", "id_ed25519", "id_ecdsa", "id_dsa"}
FORBIDDEN_PREFIXES = ("tfstate.", ".env")

# Addresses that are documentation, or that name no machine. RFC 5737 and RFC 2606 exist so an
# example can be copied by a stranger; every other address in this repository is a defect.
DOC_V4 = ("192.0.2.", "198.51.100.", "203.0.113.")
LOOPBACK_V4 = ("127.",)
SPECIAL_V4 = ("0.0.0.0", "255.255.255.255")
DOC_V6 = ("2001:db8:",)
LOOPBACK_V6 = ("::1", "::")
LINK_LOCAL_V6 = ("fe80:",)
MULTICAST_V6 = ("ff0",)

# Hosts that are a citation, not an identity. Each entry is an upstream project this repository
# names on purpose; anything else is a host somebody owns, and an owner's host does not belong in
# a sample. Add here only when a real citation needs it - never to silence a finding.
ALLOWED_HOSTS = (
    "github.com",              # the repository itself, and the install instructions
    "githubusercontent.com",   # raw.githubusercontent.com in examples
    "registry.terraform.io",   # provider provenance
    "registry.opentofu.org",   # the same, for OpenTofu
    "docs.pangolin.net",       # the product this stack runs
    "docs.docker.com",         # the install instructions this repo links
    "docker.com",
    "ubuntu.com",              # the guest OS
    "openssh.com",             # sshd hardening references
    "kernel.org",              # sysctl references
    "containerd.io",           # a PACKAGE name, not a host: the container runtime's own package is
                               # called containerd.io, and it is on a list of things to install
    "example.com",             # the placeholder domain, by definition
    "example.org",
    "example.net",
)
EXAMPLE_TLDS = (".invalid", ".test", ".example")
EMAIL_OK = re.compile(r"@(?:example\.(?:com|org|net)|[a-z0-9-]+\.(?:invalid|test|example))$", re.I)
# A clone URL is not a mailbox. This exact string is the one email-shaped token that is legitimate.
EMAIL_LITERALS_OK = {"git@github.com"}

# A public TLD list, deliberately short: this gate should catch the domains a person owns, not
# argue about the DNS root. A file extension is not a TLD, which is why md/yml/py/sh/tf are absent
# and why README.md, main.tf and prep.sh are not findings.
PUBLIC_TLDS = (
    "com", "net", "org", "io", "dev", "cloud", "xyz", "me", "gg", "bg", "gr", "uk", "de",
    "fr", "nl", "eu", "app", "ai", "co", "info", "biz", "site", "online", "tech", "space",
)

IPV4 = re.compile(
    r"(?<![\d.])"
    r"((?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)(?:\.(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)){3})"
    r"(?![\d.])"
)
MAC = re.compile(r"(?<![\w:])(?:[0-9a-fA-F]{2}:){5}[0-9a-fA-F]{2}(?![\w:])")
# A prefix length is part of the finding: the earlier version of this rule in another repository
# carried none, so a /64 sat inside a procedure through a whole de-identification pass.
IPV6 = re.compile(r"(?<![\w:])((?:[0-9a-fA-F]{0,4}:){2,7}[0-9a-fA-F]{0,4})(/\d{1,3})?(?![\w:])")
CLOCK = re.compile(r"^\d{1,2}:\d{2}(?::\d{2})?(?:Z)?$")
HOST = re.compile(
    r"(?<![\w@.-])((?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+([a-z]{2,24}))(?![\w-])", re.I
)
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,24}")
# Key material. The patterns are written so that the source of this file does not match them:
# a rule that has to exempt itself is a rule nobody can trust to run unmodified.
SSH_BLOB = re.compile(r"ssh-(?:ed25519|rsa|ecdsa|dss)\s+[A-Za-z0-9+/]{20,}={0,3}")
PEM_HEADER = re.compile(r"-{5}BEGIN [A-Z0-9 ]*PRIVATE KEY-{5}")
WG_KEY = re.compile(r"(?<![\w+/])[A-Za-z0-9+/]{43}=(?![\w+/])")
# The hostname convention of a machine, not of a word: a role-shaped name, a hypervisor, a
# container host, a backup server, a CI runner.
HOSTNAME = re.compile(
    r"\b(?:vps-[a-z]{1,3}-\d{2}|pve\d+|pbs\d+|docker\d{2}|core-infra-\d+|ci-runner-\d+)\b"
)


class Finding:
    __slots__ = ("line", "kind", "masked")

    def __init__(self, line: int, kind: str, masked: str) -> None:
        self.line, self.kind, self.masked = line, kind, masked

    def __str__(self) -> str:
        return f"line {self.line}: [{self.kind}] {self.masked}"


def _mask_v4(value: str) -> str:
    parts = value.split(".")
    return f"{parts[0]}.{parts[1]}.x.x"


def _mask_v6(value: str) -> str:
    return f"{value.split(':')[0]}:..."


def _mask_host(value: str) -> str:
    return f"{value.split('.')[0][:2]}...<domain>"


def _mask_email(value: str) -> str:
    return f"{value.split('@')[0][:1]}...@<domain>"


def _is_allowed_host(host: str) -> bool:
    host = host.lower().rstrip(".")
    if host.endswith(EXAMPLE_TLDS):
        return True
    return any(host == allowed or host.endswith("." + allowed) for allowed in ALLOWED_HOSTS)


def findings_for_text(text: str, deny: list[str] | None = None) -> list[Finding]:
    """Everything wrong with one file, in one pass.

    The scan and the self-test both call THIS function. That is the whole design: a self-test that
    exercises a different path than the run proves nothing about the run, and the earlier version
    of this gate in another repository had exactly that defect - it asked the raw patterns whether
    they could see a planted value, while the run also applied exemptions.
    """
    deny = deny or []
    out: list[Finding] = []
    for number, line in enumerate(text.splitlines(), start=1):
        seen: set[tuple[str, str]] = set()

        def add(kind: str, mask: str) -> None:
            if (kind, mask) not in seen:
                seen.add((kind, mask))
                out.append(Finding(number, kind, mask))

        for literal_index, literal in enumerate(deny, start=1):
            if literal and literal.lower() in line.lower():
                add(f"deny-list #{literal_index}", "<a name on the deny list>")

        mac_spans = [m.span() for m in MAC.finditer(line)]
        for match in MAC.finditer(line):
            add("mac-address", "<redacted-mac>")

        for match in IPV4.finditer(line):
            value = match.group(1)
            if value.startswith(DOC_V4) or value.startswith(LOOPBACK_V4) or value in SPECIAL_V4:
                continue
            add("ipv4", _mask_v4(value))

        for match in IPV6.finditer(line):
            value = match.group(1)
            if CLOCK.match(value):
                continue
            if any(start <= match.start() and match.end() <= end for start, end in mac_spans):
                continue
            if value.startswith(DOC_V6 + LOOPBACK_V6 + LINK_LOCAL_V6 + MULTICAST_V6):
                continue
            add("ipv6", _mask_v6(value))

        for match in HOST.finditer(line):
            value, tld = match.group(1), match.group(2).lower()
            if tld not in PUBLIC_TLDS:
                continue
            if _is_allowed_host(value):
                continue
            add("domain", _mask_host(value))

        for match in EMAIL.finditer(line):
            value = match.group(0)
            if value in EMAIL_LITERALS_OK or EMAIL_OK.search(value):
                continue
            add("email", _mask_email(value))

        for match in SSH_BLOB.finditer(line):
            add("ssh-key", "<redacted-key-material>")
        for match in PEM_HEADER.finditer(line):
            add("private-key", "<redacted-key-material>")
        for match in WG_KEY.finditer(line):
            add("wireguard-key", "<redacted-key-material>")
        for match in HOSTNAME.finditer(line):
            add("hostname", f"{match.group(0)[:3]}...<host>")
    return out


def read_allowlist(path: pathlib.Path) -> tuple[dict[str, tuple[str, int]], list[str]]:
    """Parse `path | reason | max` entries. A declared path that does not exist is an error: an
    exemption for a file that is not there is a silent hole that looks like policy."""
    entries: dict[str, tuple[str, int]] = {}
    problems: list[str] = []
    if not path.is_file():
        return entries, problems
    for number, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = [p.strip() for p in line.split("|")]
        if len(parts) != 3:
            problems.append(f"{path.name}:{number}: expected `path | reason | max`")
            continue
        rel, reason, maximum = parts
        if len(reason) < 12:
            problems.append(f"{path.name}:{number}: the reason must say why, not `{reason}`")
            continue
        try:
            limit = int(maximum)
        except ValueError:
            problems.append(f"{path.name}:{number}: max must be an integer, got `{maximum}`")
            continue
        if limit < 1:
            problems.append(f"{path.name}:{number}: max must be at least 1")
            continue
        if not (ROOT / rel).exists():
            problems.append(f"{path.name}:{number}: exempted path `{rel}` does not exist")
            continue
        entries[rel] = (reason, limit)
    return entries, problems


def load_deny_list(path: pathlib.Path | None) -> list[str]:
    if path is None or not path.is_file():
        return []
    out: list[str] = []
    for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw.strip()
        if line and not line.startswith("#"):
            out.append(line)
    return out


def candidate_files(
    include_untracked: bool,
) -> tuple[list[pathlib.Path], list[str], int, int, list[str]]:
    """The files that would be published.

    Returns (files to scan, every name considered, skipped count, problems). The name list is kept
    separately from the scan list because one file must be checked for being *tracked* while never
    being *read*: the deny list itself. A version of this function that dropped it from both lists
    passed a repository that had committed its own deny list - it counted the file as "skipped" and
    exited clean.
    """
    problems: list[str] = []
    try:
        listing = subprocess.run(
            ["git", "-C", str(ROOT), "ls-files", "-z"],
            capture_output=True, check=True,
        ).stdout.split(b"\0")
        tracked = [n.decode("utf-8", "surrogateescape") for n in listing if n]
        names = list(tracked)
        if include_untracked:
            extra = subprocess.run(
                ["git", "-C", str(ROOT), "ls-files", "-z", "--others", "--exclude-standard"],
                capture_output=True, check=True,
            ).stdout.split(b"\0")
            names += [n.decode("utf-8", "surrogateescape") for n in extra if n]
    except (subprocess.CalledProcessError, FileNotFoundError) as exc:
        return [], [], 0, 0, [f"git could not list files: {exc}"]

    deny_rel = LOCAL_LITERALS.relative_to(ROOT).as_posix()
    files: list[pathlib.Path] = []
    skipped = 0
    generated = 0
    for name in sorted(set(names)):
        path = ROOT / name
        if name == deny_rel:
            skipped += 1  # never read: reading it would print what it protects
            continue
        if path.name in GENERATED_NAMES:
            generated += 1
            continue
        if path.suffix.lower() in BINARY_SUFFIXES:
            skipped += 1
            continue
        if not path.is_file():
            skipped += 1
            continue
        files.append(path)
    return files, sorted(set(names)), skipped, generated, problems


def forbidden_paths(names: list[str]) -> list[str]:
    """Files that must not be tracked at all, whatever they contain."""
    problems: list[str] = []
    deny_rel = LOCAL_LITERALS.relative_to(ROOT).as_posix()
    for name in names:
        path = pathlib.PurePosixPath(name)
        suffix = path.suffix.lower()
        if name == deny_rel:
            problems.append(f"{name}: the deny list must never be committed")
            continue
        if suffix in FORBIDDEN_SUFFIXES:
            problems.append(f"{name}: a `{suffix}` file must not be tracked")
            continue
        if path.name in FORBIDDEN_NAMES:
            problems.append(f"{name}: a private-key file name must not be tracked")
            continue
        if path.name.startswith(FORBIDDEN_PREFIXES) and not path.name.endswith(".example"):
            problems.append(f"{name}: an environment or state file must not be tracked")
    return problems


def scan(files: list[pathlib.Path], deny: list[str], allow: dict[str, tuple[str, int]]) -> tuple[int, list[str]]:
    findings = 0
    report: list[str] = []
    for path in files:
        rel = path.relative_to(ROOT).as_posix()
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            report.append(f"{rel}: NOT EVALUATED - not UTF-8 text, and not a known binary suffix")
            findings += 1
            continue
        except OSError as exc:
            report.append(f"{rel}: NOT EVALUATED - {exc}")
            findings += 1
            continue
        hits = findings_for_text(text, deny)
        if not hits:
            continue
        if rel in allow:
            reason, limit = allow[rel]
            if len(hits) > limit:
                report.append(
                    f"{rel}: {len(hits)} findings, above the declared limit of {limit} "
                    f"({reason})"
                )
                findings += 1
            else:
                report.append(f"{rel}: {len(hits)} finding(s) within its declared exemption ({reason})")
            continue
        for hit in hits:
            report.append(f"{rel}:{hit}")
            findings += 1
    return findings, report


def _join(separator: str, *parts: str) -> str:
    """Build a fixture value at run time, from parts.

    The self-test needs an address, a domain, a host name and key material in order to prove the
    rules see them. Written literally, those fixtures would be the exact thing this gate forbids,
    inside the gate, and the only honest repair would be an exemption for this file. Assembled
    from parts, the source text never contains a complete identity, so this file passes its own
    scan with no exemption at all - which is the only version of "the rule applies to me too" that
    is worth anything.
    """
    return separator.join(parts)


SELFTEST_CASES: tuple[tuple[str, str, str], ...] = (
    # (case name, file body, expected class, or "" when the line must be clean)
    ("rfc1918 address", f"the guest answers at {_join('.', '192', '168', '11', '11')}\n", "ipv4"),
    ("carrier-grade address", f"tunnel peer {_join('.', '100', '94', '243', '78')}\n", "ipv4"),
    ("public address", f"edge {_join('.', '13', '140', '29', '203')}\n", "ipv4"),
    ("documentation address is clean", f"example {_join('.', '192', '0', '2', '10')}/24\n", ""),
    ("loopback is clean", "bind 127.0.0.1:8006\n", ""),
    ("ipv6 prefix", f"delegated {_join(':', '2a01', '8740', '1', '743', '', '3e2b')}/64\n", "ipv6"),
    ("documentation ipv6 is clean", "rule 2001:db8::/32\n", ""),
    ("clock is not an address", "started 12:34:56\n", ""),
    ("owned domain", "dashboard at " + "git." + "example" + "-owner" + ".com\n", "domain"),
    ("allowed citation", "see docs.pangolin.net/self-host\n", ""),
    ("file extension is not a domain", "edit README.md and main.tf\n", ""),
    ("owned email", "contact nick@" + "example" + "-owner" + ".com\n", "email"),
    ("placeholder email is clean", "contact jane@example.com\n", ""),
    ("clone url is not a mailbox", "git clone git@github.com:owner/repo.git\n", ""),
    ("mac address", "nic " + ":".join(["bc", "24", "11", "71", "50", "39"]) + "\n", "mac-address"),
    ("ssh public key", "ssh-" + "ed25519 " + "AAAAC3NzaC1lZDI1NTE5" + "AAAAIExample\n", "ssh-key"),
    ("pem header", "-" * 5 + "BEGIN OPENSSH PRIVATE KEY" + "-" * 5 + "\n", "private-key"),
    ("hostname shape", "rebuild " + "-".join(["vps", "sof", "01"]) + " from scratch\n", "hostname"),
    ("hypervisor name", "on " + "pve" + "01 the guest stops\n", "hostname"),
    ("prose is clean", "The module clones a template and the playbook hardens sshd.\n", ""),
    ("yaml keys are clean", "become: true\n  - name: install docker\n", ""),
)


def self_test() -> int:
    failures = 0
    with tempfile.TemporaryDirectory(prefix="literals-selftest-") as tmp:
        tmpdir = pathlib.Path(tmp)
        for name, body, expected in SELFTEST_CASES:
            path = tmpdir / "fixture.txt"
            path.write_text(body, encoding="utf-8")
            found = {f.kind for f in findings_for_text(body)}
            ok = expected in found if expected else not found
            print(f"  {'PASS' if ok else 'FAIL'}  {name}: expected {expected or 'clean'}, got {sorted(found) or 'clean'}")
            failures += 0 if ok else 1

        # A deny-list entry must be caught, and its value must never reach the output.
        secret_name = "example-owner-estate"
        hits = findings_for_text("deploy to example-owner-estate\n", [secret_name])
        leaked = any(secret_name in str(hit) for hit in hits)
        ok = bool(hits) and not leaked
        print(f"  {'PASS' if ok else 'FAIL'}  deny-list entry is caught and stays masked")
        failures += 0 if ok else 1

        # A scan of the same deny list over a clean line must find nothing.
        ok = not findings_for_text("deploy to the edge host\n", [secret_name])
        print(f"  {'PASS' if ok else 'FAIL'}  deny-list does not match unrelated text")
        failures += 0 if ok else 1

        # The allowlist must reject a path that does not exist.
        allow_path = tmpdir / "allow.txt"
        allow_path.write_text("no/such/file | because it is not there | 3\n", encoding="utf-8")
        _, problems = read_allowlist(allow_path)
        ok = bool(problems)
        print(f"  {'PASS' if ok else 'FAIL'}  allowlist rejects an exempted path that does not exist")
        failures += 0 if ok else 1

        # ... and reject an entry with no real reason.
        allow_path.write_text("README.md | x | 3\n", encoding="utf-8")
        _, problems = read_allowlist(allow_path)
        ok = bool(problems)
        print(f"  {'PASS' if ok else 'FAIL'}  allowlist rejects an empty reason")
        failures += 0 if ok else 1

        # The generated-file skip is by exact basename, so nothing a person wrote can reach it.
        ok = (".terraform.lock.hcl" in GENERATED_NAMES
              and "lock.hcl" not in GENERATED_NAMES
              and "my.terraform.lock.hcl" not in GENERATED_NAMES)
        print(f"  {'PASS' if ok else 'FAIL'}  generated-file skip matches one exact name")
        failures += 0 if ok else 1

        # An unreadable input is NOT EVALUATED, never clean.
        unreadable = tmpdir / "unreadable.txt"
        unreadable.write_bytes(b"\xff\xfe\x00binary\x00")
        try:
            unreadable.read_text(encoding="utf-8")
            ok = False
        except UnicodeDecodeError:
            ok = True
        print(f"  {'PASS' if ok else 'FAIL'}  a non-UTF-8 file raises rather than passing")
        failures += 0 if ok else 1

    print(f"self-test: {'FAILED' if failures else 'passed'} ({len(SELFTEST_CASES) + 6} cases)")
    return 1 if failures else 0


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Fail the build when host identity appears in a file.")
    parser.add_argument("--all", action="store_true", help="also scan untracked, non-ignored files")
    parser.add_argument("--self-test", action="store_true", help="prove every rule fires, and nothing else does")
    parser.add_argument("--literals-file", default=None, help="deny list (default: config/literals.local.txt)")
    parser.add_argument("--quiet", action="store_true", help="print only the summary")
    args = parser.parse_args(argv)

    if args.self_test:
        return self_test()

    deny_path = pathlib.Path(args.literals_file).expanduser() if args.literals_file else LOCAL_LITERALS
    if args.literals_file and not deny_path.is_file():
        print(f"check-literals: NOT EVALUATED - deny list {deny_path} does not exist", file=sys.stderr)
        return 2
    deny = load_deny_list(deny_path)

    allow, allow_problems = read_allowlist(ALLOW_FILE)
    files, names, skipped, generated, file_problems = candidate_files(args.all)
    problems = allow_problems + file_problems
    if problems:
        for problem in problems:
            print(f"check-literals: {problem}", file=sys.stderr)
        print("check-literals: NOT EVALUATED - the allowlist or the file listing is unusable", file=sys.stderr)
        return 2
    if not files:
        print("check-literals: NOT EVALUATED - no files to scan", file=sys.stderr)
        return 2

    path_problems = forbidden_paths(names)
    findings, report = scan(files, deny, allow)

    if not args.quiet:
        for line in report:
            print(f"  {line}")
        for problem in path_problems:
            print(f"  {problem}")

    mode = "tracked + untracked" if args.all else "tracked"
    deny_state = f"{len(deny)} entries" if deny else "not configured (shape checks only)"
    print(
        f"check-literals: {len(files)} files scanned ({mode}), {skipped} not read "
        f"(binary, absent, or the deny list itself), {generated} generated file(s) not scanned "
        f"(dependency lock hashes), "
        f"{findings} findings, deny list: {deny_state}, allowlist: {len(allow)} entr"
        f"{'y' if len(allow) == 1 else 'ies'}"
    )
    return 1 if (findings or path_problems) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
