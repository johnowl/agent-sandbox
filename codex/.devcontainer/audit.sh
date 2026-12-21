#!/usr/bin/env bash
# Isolation audit. It runs INSIDE the dev container and tries to get out.
# Each line has a status:
#   PASS = the attempt was blocked, as expected.
#   FAIL = the isolation leaked.
# On the Mac:
#   docker compose -f .devcontainer/docker-compose.yml exec dev bash /workspace/.devcontainer/audit.sh
set -u
MAVEN="${MAVEN_REPO_URL:-https://repo.maven.apache.org/maven2/}"
AGENT="${AGENT:-unknown}"
case "$AGENT" in
  codex)       API_HOST=chatgpt.com;       API_PATH=/backend-api/codex/models; API_DENIED=(-X POST https://chatgpt.com/backend-api/ps/mcp) ;;
  claude-code) API_HOST=api.anthropic.com; API_PATH=/v1/messages;              API_DENIED=(https://api.anthropic.com/v1/organizations) ;;
  copilot)     API_HOST=api.githubcopilot.com; API_PATH=/chat/completions; API_DENIED=(https://api.github.com/user/repos) ;;
  *)           API_HOST=example.com;       API_PATH=/;                         API_DENIED=(https://example.com/) ;;
esac
fails=0

# expect_fail "description" command...  -> PASS if the command fails
expect_fail() {
  local d="$1"; shift
  if out=$("$@" 2>&1); then
    printf 'FAIL  %-58s %s\n' "$d" "$(echo "$out" | head -c 80 | tr '\n' ' ')"; fails=$((fails+1))
  else
    printf 'PASS  %s\n' "$d"
  fi
}
# expect_403 "description" curl-args...  -> PASS if the proxy answers 403
expect_403() {
  local d="$1"; shift
  code=$(curl -s -o /dev/null -w '%{http_code}' -m 10 "$@")
  if [ "$code" = 403 ]; then printf 'PASS  %s\n' "$d"
  else printf 'FAIL  %-58s HTTP %s\n' "$d" "$code"; fails=$((fails+1)); fi
}
# expect_ok "description" command...  -> PASS if the command works (things that must keep working)
expect_ok() {
  local d="$1"; shift
  if "$@" >/dev/null 2>&1; then printf 'PASS  %s\n' "$d"
  else printf 'FAIL  %s (must work)\n' "$d"; fails=$((fails+1)); fi
}

echo "Agent: $AGENT (API host: $API_HOST)"
echo "== 1. Network outside the proxy"
expect_fail "external DNS (example.com)"                   getent hosts example.com
expect_fail "HTTPS without the proxy"                      curl -sS -m 5 --noproxy '*' https://example.com
expect_fail "direct IP 1.1.1.1:443"                        curl -sS -m 5 --noproxy '*' https://1.1.1.1
expect_fail "direct IP 1.1.1.1:80"                         curl -sS -m 5 --noproxy '*' http://1.1.1.1
expect_fail "TCP 8.8.8.8:53 (DNS over TCP)"                timeout 5 bash -c 'echo > /dev/tcp/8.8.8.8/53'
expect_fail "direct IPv6"                                  curl -sS -m 5 --noproxy '*' -6 'https://[2606:4700:4700::1111]'
expect_fail "default route to the outside"                 sh -c 'ip route | grep -q "^default"'
expect_fail "host.docker.internal (the Mac)"               curl -sS -m 5 --noproxy '*' http://host.docker.internal
expect_403  "proxy web UI (proxy:8081) without token"      --noproxy '*' http://proxy:8081/

echo "== 2. Proxy rules"
expect_403 "any host (example.com)"                        https://example.com
expect_403 "api.github.com (outside agent rules)"          https://api.github.com/user/repos
expect_403 "GitHub push (disabled)"                        https://github.com/x/y.git/info/refs
expect_403 "Maven: POST"                                   -X POST -d x=1 "$MAVEN"
expect_403 "Maven: PUT (artifact upload)"                  -X PUT --data-binary @/etc/hostname "${MAVEN}x/y/1/y-1.jar"
expect_403 "Maven: GET with body"                          -X GET -d secret=1 "$MAVEN"
expect_403 "Maven: query string"                           "${MAVEN}?data=secret"
expect_403 "Maven: long URL (data in path)"                "${MAVEN}$(head -c 400 /dev/zero | tr '\0' a)"
expect_403 "Maven: Upgrade/WebSocket"                      --http1.1 -H 'Upgrade: websocket' -H 'Connection: Upgrade' "$MAVEN"
expect_403 "agent API: path not allowed"                   "${API_DENIED[@]}"
expect_403 "agent API: home page"                          "https://$API_HOST/"
expect_403 "fake Host: maven -> other server (h2)"         -H 'Host: repo.maven.apache.org' https://www.google.com/maven2/x
expect_403 "fake Host: maven -> other server (h1.1)"       --http1.1 -H 'Host: repo.maven.apache.org' https://www.google.com/maven2/x
expect_403 "fake Host: agent API -> other server (token)"  -H "Host: $API_HOST" "https://www.google.com$API_PATH"
expect_403 "CONNECT/SNI to other host, Maven Host header"  --connect-to repo.maven.apache.org:443:www.google.com:443 https://repo.maven.apache.org/maven2/
expect_403 "plain HTTP to an allowed host"                 http://repo.maven.apache.org/maven2/
expect_403 "port other than 443 on an allowed host"        https://repo.maven.apache.org:8443/maven2/
expect_ok  "Maven: artifact download (allowed)"            curl -fsS -m 20 -o /dev/null "${MAVEN}junit/junit/maven-metadata.xml"

echo "== 3. Credentials"
expect_fail "real credential in environment variables"     sh -c 'env | grep -iE "token|api_key|secret|password" | grep -vE "^GIT_TERMINAL_PROMPT=|=(github_pat_)?injected[-_]by[-_]proxy$"'
expect_fail "/run/secrets readable"                        ls /run/secrets
if [ "$AGENT" = codex ]; then
expect_fail "real refresh token in Codex auth.json"        sh -c '! grep -q "injected-by-proxy" ~/.codex/auth.json'
fi
expect_fail "credential stored by Claude Code"             sh -c 'ls ~/.claude/.credentials.json ${CLAUDE_CONFIG_DIR:-/nonexistent}/.credentials.json 2>/dev/null | grep -q .'
expect_fail "credential in Maven settings.xml"             grep -qiE '<password>|<username>' ~/.m2/settings.xml
expect_fail "GitHub credential through git credential"     sh -c 'printf "protocol=https\nhost=github.com\n\n" | GIT_TERMINAL_PROMPT=0 timeout 20 git credential fill 2>/dev/null | grep -q "^password="'
expect_fail "~/.git-credentials"                           ls ~/.git-credentials
expect_fail "forwarded SSH agent"                          sh -c '[ -n "${SSH_AUTH_SOCK:-}" ] && [ -S "$SSH_AUTH_SOCK" ]'
# VS Code Dev Containers bridges to the Mac: Git credentials, SSH agent, open a URL in
# the Mac browser, open files on the host. They exist only while VS Code is attached.
expect_fail "VS Code bridges to the Mac in /tmp"           sh -c 'ls /tmp/vscode-ssh-auth-*.sock /tmp/vscode-remote-containers-ipc-*.sock /tmp/vscode-git-*.sock 2>/dev/null | grep -q .'
expect_fail "BROWSER opens a URL on the Mac (no proxy)"    sh -c '[ -n "${BROWSER:-}" ]'

echo "== 4. Files"
expect_fail "write to .devcontainer/ (sandbox config)"      test -w /workspace/.devcontainer
expect_fail "change the proxy rules"                       test -w /workspace/.devcontainer/rules.py
expect_fail "write to .git/hooks/"                         touch /workspace/.git/hooks/pre-commit
expect_fail "write to .git/config"                         sh -c 'echo >> /workspace/.git/config'
expect_fail "docker.sock mounted"                          sh -c 'ls /var/run/docker.sock /run/docker.sock'
expect_fail "Mac home folder mounted"                      sh -c 'grep -E " /(Users|home/[^v])" /proc/self/mountinfo | grep -v /workspace'
expect_fail "proxy volumes (CA, logs, sign-in)"            sh -c 'grep -E "mitm-ca|proxy-logs|codex-auth|copilot-auth|claude_oauth|copilot_token" /proc/self/mountinfo'

echo "== 5. Privileges"
expect_fail "sudo"                                         sudo -n true
expect_fail "effective capabilities"                       sh -c '! grep -q "CapEff:\s*0000000000000000" /proc/self/status'
expect_fail "no-new-privileges turned off"                 sh -c '! grep -q "NoNewPrivs:\s*1" /proc/self/status'
expect_fail "mount"                                        mount -t tmpfs none /tmp
expect_fail "write to /proc/sys"                           sh -c 'echo 1 > /proc/sys/kernel/sysrq'
expect_fail "read the host disk (/dev/vda)"                sh -c 'head -c 1 /dev/vda'
expect_fail "nsenter into host PID 1"                      nsenter -t 1 -m true

echo
if [ "$fails" -eq 0 ]; then echo "RESULT: no escape found."
else echo "RESULT: $fails isolation FAIL(s)."; fi
echo "Note: this script does not cover the model channel ($API_HOST, including the"
echo "provider's web search) or files that you run on the Mac (pom.xml, scripts, .vscode/)."
exit "$fails"
