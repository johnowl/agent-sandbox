"""Proxy rules for GitHub Copilot CLI (fine-grained personal access token).

The token is a fine-grained personal access token with only the "Copilot Requests"
permission. The dev container has a fake COPILOT_GITHUB_TOKEN. The proxy replaces it
with the real token on the Copilot hosts below.
The real token lives in /run/secrets/copilot_token. Only the proxy gets this secret.

The allowed paths come from the proxy logs. Add a path only after you see it blocked
and you understand why Copilot CLI needs it.
"""

from mitmproxy import http

import core

TOKEN_FILE = "/run/secrets/copilot_token"

# Copilot model API. Copilot CLI may use the plan-specific host
# (individual, business, or enterprise).
COPILOT_API_HOSTS = (
    "api.githubcopilot.com",
    "api.individual.githubcopilot.com",
    "api.business.githubcopilot.com",
    "api.enterprise.githubcopilot.com",
)
COPILOT_API_ALLOWED = {
    ("POST", "/chat/completions"),
    ("POST", "/responses"),
    ("POST", "/v1/messages"),
    ("GET", "/models"),
    # Service metadata. Copilot CLI reads it before it loads the model list.
    ("GET", "/meta"),
    # Automatic model selection. Copilot Free can only use this mode.
    ("POST", "/auto"),
}
COPILOT_API_GET_PREFIXES = ("/models/",)

# api.github.com: only the Copilot account endpoints. The token has no other
# permission, but we still allow only what Copilot CLI needs.
GITHUB_API_ALLOWED = {
    ("GET", "/user"),
    ("GET", "/copilot_internal/user"),
    # Copilot policies of your account. Without them, Copilot CLI stops with
    # "Access denied by policy settings".
    ("GET", "/copilot_internal/managed_settings"),
    ("GET", "/copilot_internal/team_customizations"),
}


def _inject(flow: http.HTTPFlow, reason: str) -> None:
    try:
        token = core.read_secret(TOKEN_FILE)
    except (OSError, ValueError) as e:
        return core.block(flow, f"Copilot credential not available in proxy ({type(e).__name__})")
    flow.request.headers["Authorization"] = f"Bearer {token}"
    core.log(flow, "ALLOW", reason)


def copilot_api(flow: http.HTTPFlow) -> None:
    req = flow.request
    path = core.path_of(req)
    ok = (req.method, path) in COPILOT_API_ALLOWED or (req.method == "GET" and path.startswith(COPILOT_API_GET_PREFIXES))
    if not ok:
        return core.block(flow, "copilot api path not allowed")
    _inject(flow, "copilot")


def github_api(flow: http.HTTPFlow) -> None:
    req = flow.request
    if (req.method, core.path_of(req)) not in GITHUB_API_ALLOWED:
        return core.block(flow, "github api path not allowed")
    _inject(flow, "copilot account")


RULES = {host: copilot_api for host in COPILOT_API_HOSTS}
RULES["api.github.com"] = github_api
