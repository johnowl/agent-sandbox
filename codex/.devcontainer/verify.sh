#!/usr/bin/env bash
# Check the sandbox configuration before Docker starts the sandbox.
#
# This script compares the .devcontainer/ folder with a copy that you approved before.
# The approved copy lives outside the project, in ~/.config/agent-sandbox/approved/.
# The agent cannot reach it. If a file is new or different, the script shows the
# difference and asks you to approve it. Without your approval, the sandbox does not start.
#
# setup.sh runs this script. VS Code runs it too (initializeCommand in devcontainer.json).
# Run it by hand to review and approve a change:
#   .devcontainer/verify.sh
set -euo pipefail

here="$(cd "$(dirname "$0")" && pwd)"
name="$(sed -n 's/^name: *//p' "$here/docker-compose.yml" | head -1)"
id="$(printf '%s' "$here" | shasum -a 256 | cut -c1-12)"
approved="${SANDBOX_APPROVED_DIR:-$HOME/.config/agent-sandbox/approved}/${name:-sandbox}-${id}"
# mitm.crt is the public CA certificate. setup.sh creates it again on each run.
exclude=(--exclude=mitm.crt --exclude=.DS_Store)

report="$(mktemp)"
trap 'rm -f "$report"' EXIT

if [ ! -d "$approved" ]; then
  echo "No approved copy of the sandbox configuration exists yet."
  echo "Review these files before you approve them:"
  (cd "$here" && find . -type f ! -name mitm.crt ! -name .DS_Store | sort | sed 's/^/  /')
elif diff -ru "${exclude[@]}" "$approved" "$here" > "$report"; then
  echo "Sandbox configuration: no change since your last approval."
  exit 0
else
  echo "The sandbox configuration changed since your last approval."
  echo "Left: approved copy. Right: current .devcontainer/ folder."
  echo "------------------------------------------------------------------"
  cat "$report"
  echo "------------------------------------------------------------------"
fi

if [ ! -t 0 ]; then
  echo
  echo "The sandbox does not start until you approve the configuration."
  echo "Run this command in a terminal: $here/verify.sh"
  exit 1
fi

echo
read -r -p "Approve this configuration? Type 'yes' to approve: " answer
if [ "$answer" != "yes" ]; then
  echo "Not approved. The sandbox does not start."
  exit 1
fi

mkdir -p "$approved"
chmod 700 "$(dirname "$approved")"
rsync -a --delete "${exclude[@]}" "$here/" "$approved/"
echo "Approved. Copy saved in $approved"
