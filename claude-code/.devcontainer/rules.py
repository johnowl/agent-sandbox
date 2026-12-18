"""Proxy rules for Claude Code (Pro/Max subscription, token from `claude setup-token`).

  * api.anthropic.com: only the paths that Claude Code uses. The proxy injects
    `Authorization: Bearer <real token>`. The container has a fake CLAUDE_CODE_OAUTH_TOKEN.
The real token lives in /run/secrets/claude_oauth_token. Only the proxy gets this secret.
"""

from mitmproxy import http

import core

TOKEN_FILE = "/run/secrets/claude_oauth_token"

# Allowed (method, exact path) pairs. Found in the proxy logs.
ALLOWED = {
    ("POST", "/v1/messages"),
    ("POST", "/v1/messages/count_tokens"),
}
# GET only: managed policies and settings of the account (found in the proxy logs),
# and the OAuth account profile and usage.
GET_PREFIXES = ("/api/claude_code/policy_limits", "/api/claude_code/settings", "/api/oauth/profile", "/api/oauth/usage")


def anthropic(flow: http.HTTPFlow) -> None:
    req = flow.request
    path = core.path_of(req)
    ok = (req.method, path) in ALLOWED or (req.method == "GET" and path.startswith(GET_PREFIXES))
    if not ok:
        return core.block(flow, "anthropic path not allowed")
    try:
        token = core.read_secret(TOKEN_FILE)
    except (OSError, ValueError) as e:
        return core.block(flow, f"Claude credential not available in proxy ({type(e).__name__})")
    req.headers["Authorization"] = f"Bearer {token}"
    core.log(flow, "ALLOW", "claude")


RULES = {"api.anthropic.com": anthropic}
