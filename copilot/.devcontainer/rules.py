"""Proxy rules for GitHub Copilot CLI (GitHub sign-in with a device code).

setup.sh runs `copilot login --device-code` in the copilot-login service. Copilot CLI
saves the real OAuth token (gho_...) in /copilot-auth/config.json. Only the proxy mounts
this volume. The dev container has a fake COPILOT_GITHUB_TOKEN. The proxy replaces it
with the real token on the Copilot hosts below.

The real token has broad permissions (for example `repo`: read and write access to all
your repositories). For this reason, the proxy allows only the Copilot paths below.

The allowed paths come from the proxy logs. Add a path only after you see it blocked
and you understand why Copilot CLI needs it.
"""

import json

from mitmproxy import http

import core

AUTH_FILE = "/copilot-auth/config.json"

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

# api.github.com: only the Copilot account endpoints. The token can do much more
# (for example, read your repositories), so we allow only what Copilot CLI needs.
GITHUB_API_ALLOWED = {
    ("GET", "/user"),
    ("GET", "/copilot_internal/user"),
    # Copilot policies of your account. Without them, Copilot CLI stops with
    # "Access denied by policy settings".
    ("GET", "/copilot_internal/managed_settings"),
    ("GET", "/copilot_internal/team_customizations"),
}


def _read_token() -> str:
    """Return the token of the last signed-in user from the Copilot CLI config file."""
    with open(AUTH_FILE, encoding="utf-8") as f:
        # The file starts with // comment lines. JSON does not allow comments.
        config = json.loads("".join(line for line in f if not line.lstrip().startswith("//")))
    tokens = config.get("authTokens") or {}
    user = config.get("lastLoggedInUser") or {}
    key = f"{user.get('host')}:{user.get('login')}"
    entry = tokens.get(key) or next(iter(tokens.values()), {})
    token = (entry.get("token") or "").strip()
    if not token:
        raise ValueError("no token in Copilot sign-in file")
    return token


def _inject(flow: http.HTTPFlow, reason: str) -> None:
    try:
        token = _read_token()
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
