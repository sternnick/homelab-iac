# A disposable Ubuntu, pinned by digest rather than by tag: a tag is a name that can be moved, and
# a test that silently runs on a different image is a test that reports on something else.
#
# systemd is the reason this is a Dockerfile and not `molecule`'s Docker driver: the roles manage
# services, and a container without an init system can only prove that files were written.
FROM ubuntu:24.04@sha256:168a88cc61bdd95c8f871e3903d4e0a525e340c2b28a70dadd6d1503ecc7c391

ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update \
    && apt-get install --yes --no-install-recommends \
        systemd \
        systemd-sysv \
        python3 \
        python3-venv \
        sudo \
        openssh-server \
        ca-certificates \
        curl \
        iproute2 \
        procps \
    && rm -rf /var/lib/apt/lists/*

# systemd is PID 1; SIGRTMIN+3 is the signal it treats as "shut down cleanly".
STOPSIGNAL SIGRTMIN+3
CMD ["/sbin/init"]
