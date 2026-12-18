"""Create the FAKE Codex auth.json for the dev container.

Runs inside the proxy. The proxy is the only place with the real auth.json.
Prints to stdout an auth.json with the same format, but the tokens have no value:
  * id_token / access_token: unsigned JWTs (alg "none"). They keep the same
    identity claims (email, plan, account id) and have a long expiry.
  * refresh_token: a fixed text.
Codex in the container uses this data only to show the account and to build
headers. The proxy drops the Authorization header and injects the real token.

Usage: python3 /addon/make_fake_auth.py [path-to-real-auth.json]
"""

import base64
import json
import sys
import time
from datetime import datetime, timezone

TEN_YEARS = 10 * 365 * 24 * 3600
PLACEHOLDER = "injected-by-proxy"


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _claims(token: str) -> dict:
    p = token.split(".")[1]
    p += "=" * (-len(p) % 4)
    return json.loads(base64.urlsafe_b64decode(p))


def _unsigned_jwt(claims: dict) -> str:
    now = int(time.time())
    claims = dict(claims, iat=now, exp=now + TEN_YEARS)
    claims.pop("nbf", None)
    header = _b64(json.dumps({"alg": "none", "typ": "JWT"}).encode())
    return f"{header}.{_b64(json.dumps(claims).encode())}.unsigned"


def fake_tokens(real_tokens: dict) -> dict:
    out = dict(real_tokens)
    out["id_token"] = _unsigned_jwt(_claims(real_tokens["id_token"]))
    out["access_token"] = _unsigned_jwt(_claims(real_tokens["access_token"]))
    out["refresh_token"] = PLACEHOLDER
    return out


def main() -> None:
    path = sys.argv[1] if len(sys.argv) > 1 else "/codex-auth/auth.json"
    with open(path, encoding="utf-8") as f:
        real = json.load(f)
    if real.get("auth_mode") != "chatgpt" or "tokens" not in real:
        sys.exit("the proxy auth.json is not a ChatGPT sign-in. Run the sign-in first.")
    fake = {k: v for k, v in real.items() if k not in ("tokens", "OPENAI_API_KEY")}
    fake["OPENAI_API_KEY"] = None
    fake["tokens"] = fake_tokens(real["tokens"])
    fake["last_refresh"] = datetime.now(timezone.utc).isoformat()
    json.dump(fake, sys.stdout, indent=2)
    sys.stdout.write("\n")


if __name__ == "__main__":
    main()
