"""Proxy rules for Codex (ChatGPT sign-in).

  * chatgpt.com: Codex backend only. The proxy injects the real access token
    and refreshes it when needed.
  * auth.openai.com: POST /oauth/token only. The proxy answers it with fake tokens.
The real auth.json lives in /codex-auth. Only the proxy mounts that volume.
"""

import asyncio
import json
import os
import threading
import time
import urllib.request
from datetime import datetime, timezone

from mitmproxy import http

import core

CODEX_AUTH_FILE = os.environ.get("CODEX_AUTH_FILE", "/codex-auth/auth.json")
TOKEN_URL = "https://auth.openai.com/oauth/token"

CHATGPT_PREFIXES = ("/backend-api/codex/",)
# Account endpoints that Codex calls before it starts (found in the proxy logs).
CHATGPT_EXTRA_GET = ("/backend-api/wham/accounts/check", "/backend-api/wham/usage")
# Telemetry: blocked. Codex works without it.
CHATGPT_DENY_PREFIXES = ("/backend-api/codex/analytics-events/",)

CREDENTIAL_HEADERS = ("ChatGPT-Account-Id",)

_auth_lock = threading.Lock()


def _credentials() -> tuple[str, str]:
    """Return the real (access_token, account_id). Refresh the token if it expires soon."""
    with _auth_lock:
        with open(CODEX_AUTH_FILE, encoding="utf-8") as f:
            auth = json.load(f)
        tokens = auth["tokens"]
        exp = core.jwt_claims(tokens["access_token"]).get("exp", 0)
        if exp - time.time() < 300:
            client_id = core.jwt_claims(tokens["id_token"])["aud"][0]
            body = json.dumps(
                {
                    "client_id": client_id,
                    "grant_type": "refresh_token",
                    "refresh_token": tokens["refresh_token"],
                    "scope": "openid profile email",
                }
            ).encode()
            req = urllib.request.Request(TOKEN_URL, data=body, headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=30) as resp:
                new = json.load(resp)
            for k in ("id_token", "access_token", "refresh_token"):
                if new.get(k):
                    tokens[k] = new[k]
            auth["last_refresh"] = datetime.now(timezone.utc).isoformat()
            tmp = CODEX_AUTH_FILE + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(auth, f, indent=2)
            os.chmod(tmp, 0o600)
            os.replace(tmp, CODEX_AUTH_FILE)
            print("proxy refreshed the Codex token", flush=True)
        account_id = tokens.get("account_id") or core.jwt_claims(tokens["id_token"])[
            "https://api.openai.com/auth"
        ]["chatgpt_account_id"]
        return tokens["access_token"], account_id


def _fake_refresh_response() -> dict:
    with open(CODEX_AUTH_FILE, encoding="utf-8") as f:
        real = json.load(f)["tokens"]
    import make_fake_auth  # /addon

    fake = make_fake_auth.fake_tokens(real)
    return {k: fake[k] for k in ("id_token", "access_token", "refresh_token")}


async def chatgpt(flow: http.HTTPFlow) -> None:
    req = flow.request
    path = core.path_of(req)
    if path.startswith(CHATGPT_DENY_PREFIXES):
        return core.block(flow, "telemetry blocked")
    extra = req.method == "GET" and path in CHATGPT_EXTRA_GET
    if not (extra or path.startswith(CHATGPT_PREFIXES)):
        return core.block(flow, "chatgpt path not allowed")
    if req.method not in ("GET", "POST"):
        return core.block(flow, "method not allowed")
    try:
        access_token, account_id = await asyncio.to_thread(_credentials)
    except Exception as e:  # noqa: BLE001
        return core.block(flow, f"Codex credential not available in proxy ({type(e).__name__})")
    req.headers["Authorization"] = f"Bearer {access_token}"
    req.headers["ChatGPT-Account-Id"] = account_id
    core.log(flow, "ALLOW", "codex")


async def auth_openai(flow: http.HTTPFlow) -> None:
    req = flow.request
    if req.method == "POST" and core.path_of(req) == "/oauth/token":
        try:
            body = await asyncio.to_thread(_fake_refresh_response)
        except Exception as e:  # noqa: BLE001
            return core.block(flow, f"Codex credential not available in proxy ({type(e).__name__})")
        core.log(flow, "FAKE", "proxy answered the container's token refresh")
        flow.response = http.Response.make(200, json.dumps(body), {"Content-Type": "application/json"})
        return
    core.block(flow, "auth path not allowed")


RULES = {"chatgpt.com": chatgpt, "auth.openai.com": auth_openai}
