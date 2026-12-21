#!/usr/bin/env bash
# Set up the Codex sandbox on the Mac. Run it from the codex/ folder:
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
docker build -t sandbox-codex-dev:local .

echo "==> 4. Codex ChatGPT sign-in. The token stays in the proxy volume only."
if dc exec -T proxy test -f /codex-auth/auth.json; then
  echo "    A sign-in already exists in the proxy. To sign in again, remove the sandbox-codex_codex-auth volume."
else
  echo "    Follow the instructions (device code). If the sign-in fails, turn on"
  echo "    'device code authorization for Codex' in your ChatGPT security settings."
  dc --profile login run --rm codex-login
fi

echo "==> 5. Start the dev container and write the FAKE auth.json for Codex."
dc up -d dev
dc exec -T proxy python3 /addon/make_fake_auth.py \
  | dc exec -T dev sh -c 'umask 077; cat > /home/vscode/.codex/auth.json'

echo
echo "Done."
echo "Terminal: docker compose -f .devcontainer/docker-compose.yml exec -it dev codex"
echo "VS Code:  open this folder and run 'Dev Containers: Reopen in Container'."
echo "Audit:    docker compose -f .devcontainer/docker-compose.yml exec dev bash /workspace/.devcontainer/audit.sh"
