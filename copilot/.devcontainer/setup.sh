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

token_file="${COPILOT_TOKEN_FILE:-$HOME/.config/agent-sandbox/copilot_token}"
if [ ! -s "$token_file" ]; then
  echo "==> 0. GitHub token for Copilot CLI. Only the proxy gets it."
  echo "    Create a fine-grained personal access token at https://github.com/settings/personal-access-tokens/new"
  echo "    - Resource owner: your personal account"
  echo "    - Permissions: Account permissions > Copilot Requests (read-only). Nothing else."
  echo "    - Expiration: short (for example, 30 days)"
  echo "    Then paste the token here. The screen does not show it:"
  read -rs token; echo
  mkdir -p "$(dirname "$token_file")"; chmod 700 "$(dirname "$token_file")"
  (umask 077; printf '%s' "$token" > "$token_file")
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

echo "==> 4. Start the dev container."
dc up -d dev

echo
echo "Done."
echo "Terminal: docker compose -f .devcontainer/docker-compose.yml exec -it dev copilot"
echo "VS Code:  open this folder and run 'Dev Containers: Reopen in Container'."
echo "Audit:    docker compose -f .devcontainer/docker-compose.yml exec dev bash /workspace/.devcontainer/audit.sh"
