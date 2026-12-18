# Image for the GitHub Copilot CLI dev container.

FROM mcr.microsoft.com/devcontainers/java:1-21-bookworm

ARG NODE_VERSION=22.24.0
ARG COPILOT_VERSION=1.0.128

# The build uses the normal Docker network. At run time, the container talks only to the proxy.
# The base image has a Yarn apt source with an expired GPG key. We do not use Yarn, so we remove it.
RUN rm -f /etc/apt/sources.list.d/yarn.list \
 && apt-get update \
 && apt-get install -y --no-install-recommends maven xz-utils \
 && rm -rf /var/lib/apt/lists/*

# Node.js (official tarball, pinned version). Copilot CLI needs Node.js 22 or later.
RUN set -eux; \
    case "$(uname -m)" in aarch64) arch=arm64 ;; x86_64) arch=x64 ;; *) exit 1 ;; esac; \
    curl -fsSL "https://nodejs.org/dist/v${NODE_VERSION}/node-v${NODE_VERSION}-linux-${arch}.tar.xz" \
      | tar -xJ -C /usr/local --strip-components=1; \
    node --version

# GitHub Copilot CLI (official npm package, pinned version).
RUN npm install -g "@github/copilot@${COPILOT_VERSION}" \
 && copilot --version

# Public CA certificate of the proxy (setup.sh creates mitm.crt). Trust it in the
# system store (curl, git), in Node.js (Copilot CLI), and in the Java truststore (Maven).
COPY mitm.crt /usr/local/share/ca-certificates/mitm.crt
RUN update-ca-certificates \
 && "$JAVA_HOME/bin/keytool" -importcert -cacerts -storepass changeit -noprompt -alias mitm \
      -file /usr/local/share/ca-certificates/mitm.crt
ENV SSL_CERT_FILE=/etc/ssl/certs/ca-certificates.crt \
    NODE_EXTRA_CA_CERTS=/etc/ssl/certs/ca-certificates.crt

COPY --chown=vscode:vscode settings.xml /home/vscode/.m2/settings.xml
RUN mkdir -p /home/vscode/.copilot && chown -R vscode:vscode /home/vscode/.m2 /home/vscode/.copilot

USER vscode
