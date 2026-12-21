# Codex sandbox

This folder runs [Codex CLI](https://github.com/openai/codex) in an isolated dev container.
Codex can edit, build, and test this Maven project. It cannot reach the internet directly,
and it never sees your real ChatGPT token.

For the full design, see the [main README](../README.md).

## Set up

Run this command in this folder:

```bash
.devcontainer/setup.sh
```

The script does these steps:

1. Starts the proxy and copies its public CA certificate to `.devcontainer/mitm.crt`.
2. Builds the dev image.
3. Signs you in to ChatGPT with a device code. Open the link, sign in, and enter the code.
   The real token stays in the `codex-auth` volume. Only the proxy mounts this volume.
4. Starts the dev container and writes a **fake** `auth.json` for Codex.

If the sign-in fails, turn on **device code authorization for Codex** in your ChatGPT security settings.

## Use Codex

From the terminal:

```bash
docker compose -f .devcontainer/docker-compose.yml exec -it dev codex
```

From VS Code:

1. Open this folder.
2. Run **Dev Containers: Reopen in Container**.
3. Click the OpenAI icon in the sidebar (extension **Codex – OpenAI's coding agent**).

If the Codex panel asks you to sign in, do not sign in there. Run `setup.sh` again instead.

## Use the Codex extension, not the VS Code Chat panel

Codex works in VS Code only through the separate extension **Codex – OpenAI's coding agent**.
It has its own panel. It does not work in the native Chat panel of VS Code.

- **Codex extension**: it runs the same Codex CLI that is in the dev container.
  It reads the fake `auth.json`, and the proxy adds the real ChatGPT token. No real credential is in the container.
- **Native Chat panel** (for example **Chat with Codex**): it goes through GitHub Copilot.
  It uses the GitHub sign-in of VS Code, so VS Code gives your real GitHub token to the dev container.
  The proxy also blocks the GitHub endpoints that it needs.
  For the details, see [The VS Code Chat panel does not work](../copilot/README.md#the-vs-code-chat-panel-does-not-work).

## Approve the configuration

The first time, `setup.sh` shows the files in `.devcontainer/` and asks you to approve them.
Later, if a file changes, the sandbox does not start until you review and approve the change:

```bash
.devcontainer/verify.sh
```

See [Configuration approval](../README.md#configuration-approval).

## Check the sandbox

```bash
# Isolation audit
docker compose -f .devcontainer/docker-compose.yml exec dev bash /workspace/.devcontainer/audit.sh

# Blocked requests
docker compose -f .devcontainer/docker-compose.yml exec proxy grep BLOCK /logs/requests.log
```

Proxy web UI: http://127.0.0.1:8081. Get the access token with
`docker compose -f .devcontainer/docker-compose.yml logs proxy | grep token=`.

## Allowed hosts

| Host | Allowed |
|---|---|
| `chatgpt.com` | `/backend-api/codex/*` (HTTP and WebSocket), `GET /backend-api/wham/accounts/check`, `GET /backend-api/wham/usage`. Telemetry is blocked. |
| `auth.openai.com` | `POST /oauth/token`. The proxy answers with fake tokens. |
| `repo.maven.apache.org` | `GET` and `HEAD` only |

Codex web search runs on OpenAI servers, not through the proxy.
