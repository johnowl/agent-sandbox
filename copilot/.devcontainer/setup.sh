#!/usr/bin/env bash
# Set up the GitHub Copilot CLI sandbox on the Mac. Run it from the copilot/ folder:
#   .devcontainer/setup.sh
set -euo pipefail
cd "$(dirname "$0")"
dc() { docker compose -f docker-compose.yml "$@"; }

# Do not start the sandbox with a configuration that you did not review.
./verify.sh

# The project must have a .git folder. Compose mounts its Git hooks and Git config as read-only.
if [ ! -d ../.git ]; then
  echo "==> 0. This folder has no .git folder. Creating a local repository."
  git -C .. init -q -b main
fi

echo "==> 1. Start the proxy only. It creates the CA in the mitm-ca volume."
dc up -d proxy
for _ in $(seq 1 30); do
  dc exec -T proxy test -f /home/mitmproxy/.mitmproxy/mitmproxy-ca-cert.pem && break
  sleep 1
done

echo "==> 2. Copy the public CA certificate (not the private key) to mitm.crt."
dc cp proxy:/home/mitmproxy/.mitmproxy/mitmproxy-ca-cert.pem mitm.crt

echo "==> 3. Build the dev image."
docker build -t sandbox-copilot-dev:local .

echo "==> 4. GitHub sign-in for Copilot CLI. The token stays in the proxy volume only."
if dc exec -T proxy test -s /copilot-auth/config.json; then
  echo "    A sign-in already exists in the proxy. To sign in again, remove the sandbox-copilot_copilot-auth volume."
else
  echo "    Open the link, sign in to GitHub, and enter the code."
  dc --profile login run --rm copilot-login
fi

echo "==> 5. Start the dev container."
dc up -d dev

echo
echo "Done."
echo "Terminal: docker compose -f .devcontainer/docker-compose.yml exec -it dev copilot"
echo "VS Code:  open this folder and run 'Dev Containers: Reopen in Container'."
echo "Audit:    docker compose -f .devcontainer/docker-compose.yml exec dev bash /workspace/.devcontainer/audit.sh"
