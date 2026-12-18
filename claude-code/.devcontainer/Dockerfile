# Image for the Claude Code dev container.

FROM mcr.microsoft.com/devcontainers/java:1-21-bookworm

ARG CLAUDE_VERSION=2.1.323

# The build uses the normal Docker network. At run time, the container talks only to the proxy.
# The base image has a Yarn apt source with an expired GPG key. We do not use Yarn, so we remove it.
RUN rm -f /etc/apt/sources.list.d/yarn.list \
 && apt-get update \
 && apt-get install -y --no-install-recommends maven \
 && rm -rf /var/lib/apt/lists/*

# Public CA certificate of the proxy (setup.sh creates mitm.crt). Trust it in the
# system store (curl, git, Claude Code) and in the Java truststore (Maven).
COPY mitm.crt /usr/local/share/ca-certificates/mitm.crt
RUN update-ca-certificates \
 && "$JAVA_HOME/bin/keytool" -importcert -cacerts -storepass changeit -noprompt -alias mitm \
      -file /usr/local/share/ca-certificates/mitm.crt
ENV SSL_CERT_FILE=/etc/ssl/certs/ca-certificates.crt \
    NODE_EXTRA_CA_CERTS=/etc/ssl/certs/ca-certificates.crt

COPY --chown=vscode:vscode settings.xml /home/vscode/.m2/settings.xml
RUN chown -R vscode:vscode /home/vscode/.m2

USER vscode
# Claude Code: official native installer, pinned version. Auto-update is off at run time.
RUN curl -fsSL https://claude.ai/install.sh | bash -s "${CLAUDE_VERSION}" \
 && /home/vscode/.local/bin/claude --version
ENV PATH=/home/vscode/.local/bin:$PATH \
    CLAUDE_CONFIG_DIR=/home/vscode/.claude
# Docker copies this file into the claude-home volume when it creates the volume.
COPY --chown=vscode:vscode claude-settings.json /home/vscode/.claude/settings.json
