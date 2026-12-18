# Image for the Codex dev container.

FROM mcr.microsoft.com/devcontainers/java:1-21-bookworm

ARG CODEX_VERSION=0.172.0

# The build uses the normal Docker network. At run time, the container talks only to the proxy.
# The base image has a Yarn apt source with an expired GPG key. We do not use Yarn, so we remove it.
RUN rm -f /etc/apt/sources.list.d/yarn.list \
 && apt-get update \
 && apt-get install -y --no-install-recommends maven \
 && rm -rf /var/lib/apt/lists/*

# Codex CLI: official binary from GitHub Releases, pinned version.
RUN set -eux; \
    arch="$(uname -m)"; \
    curl -fsSL "https://github.com/openai/codex/releases/download/rust-v${CODEX_VERSION}/codex-${arch}-unknown-linux-musl.tar.gz" \
      | tar -xz -C /tmp; \
    install -m 0755 "/tmp/codex-${arch}-unknown-linux-musl" /usr/local/bin/codex; \
    rm -f /tmp/codex-*; \
    codex --version

# Public CA certificate of the proxy (setup.sh creates mitm.crt). Trust it in the
# system store (curl, git, Codex) and in the Java truststore (Maven).
COPY mitm.crt /usr/local/share/ca-certificates/mitm.crt
RUN update-ca-certificates \
 && "$JAVA_HOME/bin/keytool" -importcert -cacerts -storepass changeit -noprompt -alias mitm \
      -file /usr/local/share/ca-certificates/mitm.crt
ENV SSL_CERT_FILE=/etc/ssl/certs/ca-certificates.crt \
    CODEX_CA_CERTIFICATE=/etc/ssl/certs/ca-certificates.crt

COPY --chown=vscode:vscode settings.xml /home/vscode/.m2/settings.xml
# Docker copies this file into the codex-home volume when it creates the volume.
# setup.sh writes the fake auth.json.
COPY --chown=vscode:vscode codex-config.toml /home/vscode/.codex/config.toml
RUN chown -R vscode:vscode /home/vscode/.m2 /home/vscode/.codex

USER vscode
