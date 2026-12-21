# Claude Code sandbox

This folder runs [Claude Code](https://docs.anthropic.com/en/docs/claude-code) in an isolated dev container.
Claude Code can edit, build, and test this Maven project. It cannot reach the internet directly,
and it never sees your real token.

For the full design, see the [main README](../README.md).

## Set up

You need a Claude Pro or Max subscription and the `claude` command on your Mac.

Run this command in this folder:

```bash
.devcontainer/setup.sh
```

The script asks for a token:

1. In another terminal, run `claude setup-token`.
2. Copy the token that it shows. It starts with `sk-ant-oat01-`. The token is valid for about one year.
3. Paste the token into the setup script. The screen does not show it.

The script saves the token in `~/.config/agent-sandbox/claude_oauth_token`.
This file is outside the project. Docker Compose gives it to the proxy only.
The dev container has `CLAUDE_CODE_OAUTH_TOKEN=injected-by-proxy`, which is a fake token.

## Use Claude Code

From the terminal:

```bash
docker compose -f .devcontainer/docker-compose.yml exec -it dev claude
```

From VS Code:

1. Open this folder.
2. Run **Dev Containers: Reopen in Container**.
3. Click the Claude icon in the sidebar (extension **Claude Code**).

If Claude Code asks you to sign in, do not sign in there. Check the token file instead.

## Check that you use your subscription

The sandbox must use your Pro or Max plan, like Claude Code on your Mac.
If the token is not a subscription token, the requests use your API credits (Claude Console) instead.

To check it:

1. Send one message to Claude Code. For example:

   ```bash
   docker compose -f .devcontainer/docker-compose.yml exec dev claude -p "Reply with only: ok"
   ```

2. Open the proxy web UI (http://127.0.0.1:8082) and select the last `POST /v1/messages` request.
3. Look at the **response** headers:

| Response headers | Billing |
|---|---|
| `anthropic-ratelimit-unified-status`, `anthropic-ratelimit-unified-5h-utilization`, `anthropic-ratelimit-unified-7d-utilization` | Your subscription. This is correct. |
| `anthropic-ratelimit-requests-limit`, `anthropic-ratelimit-tokens-limit` | Your API credits. The token is wrong. |

You can see the same problem in the Claude Code panel of VS Code:
`Credit balance is too low`. This error means that the request used API credits and you have none left.

To fix it:

1. Run `claude setup-token` on your Mac.
2. Check that the new token starts with `sk-ant-oat01-`. Do not use other tokens or API keys.
3. Write the token to `~/.config/agent-sandbox/claude_oauth_token`.
4. Restart the proxy:

   ```bash
   docker compose -f .devcontainer/docker-compose.yml restart proxy
   ```

5. Check the response headers again.

If you do not use the old token anymore, revoke it.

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

Proxy web UI: http://127.0.0.1:8082. Get the access token with
`docker compose -f .devcontainer/docker-compose.yml logs proxy | grep token=`.

## Allowed hosts

| Host | Allowed |
|---|---|
| `api.anthropic.com` | `POST /v1/messages`, `POST /v1/messages/count_tokens`. `GET` for account policies, settings, profile, and usage. |
| `repo.maven.apache.org` | `GET` and `HEAD` only |

Claude Code web search runs on Anthropic servers, not through the proxy.
The `WebFetch` tool runs in the dev container, so the proxy blocks it.

## Troubleshooting

| Problem | Solution |
|---|---|
| `401 Invalid bearer token` | The token is wrong or expired. Run `claude setup-token` again and update `~/.config/agent-sandbox/claude_oauth_token`. Then run `docker compose -f .devcontainer/docker-compose.yml up -d --force-recreate proxy`. |
