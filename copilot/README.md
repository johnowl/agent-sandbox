# GitHub Copilot CLI sandbox

This folder runs [GitHub Copilot CLI](https://docs.github.com/en/copilot/how-tos/copilot-cli) in an isolated dev container.
Copilot CLI can edit, build, and test this Maven project. It cannot reach the internet directly,
and it never sees your real GitHub token.

For the full design, see the [main README](../README.md).

## Set up

You need a GitHub Copilot subscription.

1. Create a fine-grained personal access token at
   https://github.com/settings/personal-access-tokens/new:
   - **Resource owner**: your personal account. Organization-owned tokens do not work.
   - **Permissions**: Account permissions > **Copilot Requests**. Add nothing else.
   - **Expiration**: short, for example 30 days.

   The Copilot Free plan also works. On the Business or Enterprise plan, your administrator must allow Copilot CLI.
2. Run this command in this folder:

   ```bash
   .devcontainer/setup.sh
   ```

3. Paste the token when the script asks for it. The screen does not show it.

The script saves the token in `~/.config/agent-sandbox/copilot_token`.
This file is outside the project. Docker Compose gives it to the proxy only.
The dev container has `COPILOT_GITHUB_TOKEN=github_pat_injected_by_proxy`, which is a fake token.

Classic tokens (`ghp_...`) do not work with Copilot CLI.

## Use Copilot CLI

From the terminal:

```bash
docker compose -f .devcontainer/docker-compose.yml exec -it dev copilot
```

From VS Code: open this folder, run **Dev Containers: Reopen in Container**, and run `copilot` in the terminal.

## The VS Code Chat panel does not work

Use Copilot CLI in the terminal. The Chat panel of VS Code does not work in this sandbox.
This is a design decision, not a bug.

Copilot CLI and the Chat panel use different credentials:

| | Copilot CLI (terminal) | VS Code Chat panel |
|---|---|---|
| Credential | Fine-grained personal access token | OAuth token from your VS Code GitHub sign-in |
| Where the real token is | In the proxy only | In the dev container (VS Code gives it to the Chat extension) |
| Permissions | Copilot Requests only | All scopes that your VS Code extensions asked for, often `repo` and `workflow` |
| Expiration | Short (you choose) | Until you revoke it |

When you send a message in the Chat panel, this happens:

1. The Chat extension tries to exchange your OAuth token for a Copilot token
   (`GET api.github.com/copilot_internal/v2/token`). The proxy blocks this request.
2. The extension calls the model API. The proxy removes the OAuth token and adds the personal access token.
3. GitHub rejects the request: `Personal Access Tokens are not supported for this endpoint`.

The proxy could let your OAuth token pass. We do not do this: the real token would be in the dev container,
and it can read and write all your repositories. The personal access token can only send Copilot requests.

The built-in **Copilot CLI sessions** of VS Code Chat have the same problem.
They use the VS Code GitHub sign-in, not the token of the sandbox.

### Keep your GitHub token out of the dev container

VS Code gives your GitHub token to an extension in the dev container when the extension asks for it.
The proxy removes the token from every request, but the token is still in the dev container.
To keep it out, use one of these options:

- Sign out of GitHub in VS Code (**Accounts** > GitHub > **Sign Out**) while you use the sandbox.
- Use a separate VS Code instance that has no GitHub sign-in:

  ```bash
  code --user-data-dir ~/.vscode-sandbox --extensions-dir ~/.vscode-sandbox/ext .
  ```

  Install only the Dev Containers extension in this instance. VS Code profiles are not enough:
  all profiles share the same accounts.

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

Proxy web UI: http://127.0.0.1:8083. Get the access token with
`docker compose -f .devcontainer/docker-compose.yml logs proxy | grep token=`.

## Allowed hosts

| Host | Allowed |
|---|---|
| `api.github.com` | `GET /user`, `GET /copilot_internal/user`, `GET /copilot_internal/managed_settings`, `GET /copilot_internal/team_customizations` |
| `api.githubcopilot.com` and the plan hosts (`api.individual.`, `api.business.`, `api.enterprise.`) | `POST /chat/completions`, `POST /responses`, `POST /v1/messages`, `POST /auto`, `GET /models`, `GET /meta` |
| `repo.maven.apache.org` | `GET` and `HEAD` only |

We tested these rules with a real token on the Copilot Free plan.
On the Business or Enterprise plan, Copilot CLI may need more paths.
Check the blocked requests, and add only the paths that it needs to `rules.py`.

Copilot CLI works without these requests, so the proxy blocks them:

- Telemetry (`telemetry.*.githubcopilot.com`) and experiments (`exp.*.githubcopilot.com`)
- The update check (`api.github.com/repos/github/copilot-cli/releases`)
- The GitHub MCP server (`POST /mcp/readonly`). It reads GitHub data and sends request bodies out of the sandbox.
