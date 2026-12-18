"""mitmproxy addon. The proxy is the only way out of the dev container.

Shared rules:
  * Remove every credential header that the client sends.
  * Pick the rule by the REAL destination of the connection. The Host header
    (or :authority) and the TLS SNI must match that destination.
  * Allow HTTPS on port 443 only.
  * Maven repository: read-only. github.com: only when GITHUB_REPO is set.
  * Agent hosts: defined in /addon/agent_rules.py (one file per agent).
  * Any other host: 403.
Every decision goes to /logs/requests.log. The dev container cannot mount that volume.
"""

import inspect

from mitmproxy import http

import agent_rules
import core

# Credential headers: removed from client requests and masked in the web UI.
CREDENTIAL_HEADERS = ("Authorization", "Proxy-Authorization", "x-api-key") + tuple(
    getattr(agent_rules, "CREDENTIAL_HEADERS", ())
)

RULES = {core.MAVEN_HOST: core.maven, "github.com": core.github}
RULES.update({h.lower(): fn for h, fn in agent_rules.RULES.items()})


def _norm(h: str | None) -> str:
    return (h or "").strip().lower().rstrip(".")


def _strip_port(h: str | None) -> str:
    if not h:
        return ""
    if h.startswith("["):  # IPv6 literal
        return h.split("]")[0] + "]"
    return h.rsplit(":", 1)[0] if h.count(":") == 1 else h


async def request(flow: http.HTTPFlow) -> None:
    req = flow.request
    for h in CREDENTIAL_HEADERS:
        req.headers.pop(h, None)

    # The client controls the Host header. If we trusted it, a request with
    # "Host: chatgpt.com" sent to another server would receive the real token.
    host = _norm(req.host)
    header_host = _norm(_strip_port(req.host_header))
    if header_host and header_host != host:
        return core.block(flow, "Host header does not match destination")
    sni = _norm(flow.client_conn.sni)
    if req.scheme == "https" and sni and sni != host:
        return core.block(flow, "SNI does not match destination")
    if req.scheme != "https" or req.port != 443:
        return core.block(flow, "only https on port 443")

    rule = RULES.get(host)
    if rule is None:
        return core.block(flow, "host not allowed")
    result = rule(flow)
    if inspect.isawaitable(result):
        await result


def response(flow: http.HTTPFlow) -> None:
    """The request has left. Mask injected credentials in the copy shown in mitmweb."""
    for h in CREDENTIAL_HEADERS:
        if h in flow.request.headers:
            flow.request.headers[h] = "[injected by proxy - hidden]"


def error(flow: http.HTTPFlow) -> None:
    response(flow)
