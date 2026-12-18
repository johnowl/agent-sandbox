"""Shared proxy functions: logging, blocking, Maven and GitHub rules, secret reading.

filter.py (the mitmproxy addon) uses this module.
Each agent's rules (/addon/agent_rules.py) also use it.
"""

import base64
import json
import os
import re
from datetime import datetime, timezone

from mitmproxy import http

MAVEN_HOST = os.environ.get("MAVEN_HOST", "maven-repo.local").lower()
GITHUB_REPO = os.environ.get("GITHUB_REPO", "").strip()  # "owner/repo". Empty = push disabled.
LOG_FILE = os.environ.get("PROXY_LOG_FILE", "/logs/requests.log")
MAX_URL = 300


# --------------------------------------------------------------------------- helpers

def log(flow: http.HTTPFlow, decision: str, reason: str = "") -> None:
    """Write one JSON line per decision to stdout and to the log volume."""
    req = flow.request
    line = json.dumps(
        {
            "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "decision": decision,
            "reason": reason,
            "method": req.method,
            "host": req.host,
            "host_header": req.host_header,
            "path": req.path[:500],
            "ws": bool(req.headers.get("Upgrade")),
        },
        ensure_ascii=False,
    )
    print(line, flush=True)
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except OSError as e:
        print(f"cannot write log: {e}", flush=True)


def block(flow: http.HTTPFlow, reason: str) -> None:
    """Answer 403 with a short reason. The request never leaves the proxy."""
    log(flow, "BLOCK", reason)
    flow.response = http.Response.make(403, f"blocked by proxy: {reason}\n", {"Content-Type": "text/plain"})


def has_body(req: http.Request) -> bool:
    if req.raw_content:
        return True
    cl = req.headers.get("Content-Length")
    if cl is not None and cl.strip() != "0":
        return True
    return "Transfer-Encoding" in req.headers


def read_secret(path: str) -> str:
    with open(path, encoding="utf-8") as f:
        value = f.read().strip()
    if not value:
        raise ValueError(f"empty secret: {path}")
    return value


def jwt_claims(token: str) -> dict:
    """Decode the JWT payload. No signature check: we only read our own tokens."""
    payload = token.split(".")[1]
    payload += "=" * (-len(payload) % 4)
    return json.loads(base64.urlsafe_b64decode(payload))


def path_of(req: http.Request) -> str:
    return req.path.split("?")[0]


# --------------------------------------------------------------------------- Maven (read-only)

def maven(flow: http.HTTPFlow) -> None:
    req = flow.request
    if req.method not in ("GET", "HEAD"):
        return block(flow, "method not allowed")
    if has_body(req):
        return block(flow, "request body not allowed")
    if "Upgrade" in req.headers:
        return block(flow, "upgrade/websocket not allowed")
    if req.query:
        return block(flow, "query string not allowed")
    if len(req.pretty_url) > MAX_URL:
        return block(flow, "url too long")
    log(flow, "ALLOW", "maven")


# --------------------------------------------------------------------------- GitHub (push to agent/* only)

GH_TOKEN_FILE = "/run/secrets/gh_token"
_PKT_REF = re.compile(rb"^([0-9a-f]{40}) ([0-9a-f]{40}) ([^\x00\n]+)")


def github(flow: http.HTTPFlow) -> None:
    req = flow.request
    if not GITHUB_REPO:
        return block(flow, "host not allowed")
    base = f"/{GITHUB_REPO}.git/"
    path = path_of(req)
    if not path.startswith(base):
        return block(flow, "repository not allowed")
    op = path[len(base):]
    if req.method == "GET" and op == "info/refs":
        pass
    elif req.method == "POST" and op == "git-upload-pack":
        pass
    elif req.method == "POST" and op == "git-receive-pack":
        # Read the "old new ref" commands at the start of the body (pkt-line format).
        try:
            data = req.content or b""
            commands = []
            i = 0
            while i + 4 <= len(data):
                size = int(data[i:i + 4], 16)
                if size == 0:
                    break
                commands.append(data[i + 4:i + size])
                i += size
        except Exception:  # noqa: BLE001
            return block(flow, "cannot read push body")
        if not commands:
            return block(flow, "cannot read push body")
        for cmd in commands:
            m = _PKT_REF.match(cmd)
            if not m:
                return block(flow, "cannot read push body")
            new, ref = m.group(2), m.group(3).decode(errors="replace")
            if set(new) == {ord("0")}:
                return block(flow, "ref deletion not allowed")
            if not ref.startswith("refs/heads/agent/"):
                return block(flow, "ref not allowed")
    else:
        return block(flow, "git operation not allowed")
    try:
        token = read_secret(GH_TOKEN_FILE)
    except (OSError, ValueError):
        return block(flow, "github token missing in proxy")
    cred = base64.b64encode(f"x-access-token:{token}".encode()).decode()
    req.headers["Authorization"] = f"Basic {cred}"
    log(flow, "ALLOW", "github")
