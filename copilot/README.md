# GitHub Copilot CLI sandbox

This folder runs [GitHub Copilot CLI](https://docs.github.com/en/copilot/how-tos/copilot-cli) in an isolated dev container.
Copilot CLI can edit, build, and test this Maven project. It cannot reach the internet directly,
and it never sees your real GitHub token.

For the full design, see the [main README](../README.md).

## Set up

You need a GitHub Copilot plan. The Copilot Free plan also works.
On the Business or Enterprise plan, your administrator must allow Copilot CLI.

Run this command in this folder:

```bash
.devcontainer/setup.sh
```

The script signs you in to GitHub with a device code, like the Codex sandbox:

1. It shows a link (https://github.com/login/device) and a code.
2. Open the link on your Mac, sign in to GitHub, and enter the code.
3. The script continues when you approve the sign-in.

You do not create, copy, or paste a token.

The sign-in runs in a separate container (`copilot-login`), which has no access to your project.
Copilot CLI saves the real token in the `copilot-auth` volume. Only the proxy mounts this volume.
The dev container has `COPILOT_GITHUB_TOKEN=github_pat_injected_by_proxy`, which is a fake token.

To sign in again, for example with another account, remove the volume and run `setup.sh` again:

```bash
docker compose -f .devcontainer/docker-compose.yml down
docker volume rm sandbox-copilot_copilot-auth
.devcontainer/setup.sh
```

### Risk: the sign-in token has broad permissions

The device code sign-in is easier, but its token can do more than a token that you create by hand:

| | Device code sign-in (this sandbox) | Fine-grained personal access token |
|---|---|---|
| Steps for you | Open a link, enter a code | Create a token on GitHub, copy it, paste it |
| Works with company SSO and token policies | Yes | Only if your organization allows personal access tokens |
| Token | OAuth token of the Copilot CLI app (`gho_...`) | `github_pat_...` |
| Permissions | `repo`, `read:org`, `read:user`, `gist`, `codespace`, `write:plugin_gateway_connections` | Copilot Requests only |
| Expiration | None. It is valid until you revoke it. | You choose, for example 30 days |
| If the token leaks | Read and write access to **all your repositories**, including private and company repositories | Copilot requests only |

The sandbox keeps the token away from the agent:

- The token is only in the `copilot-auth` volume. The dev container never mounts it.
- The proxy sends the token only to the Copilot paths in [Allowed hosts](#allowed-hosts).
  The agent cannot use it to read or change your repositories.

The risk is outside the agent: anyone who can read Docker volumes on your Mac can read the token.
To limit the risk:

- Revoke the token when you stop using the sandbox: https://github.com/settings/applications >
  **Authorized OAuth Apps** > **GitHub Copilot CLI** > **Revoke**.
  This also signs out Copilot CLI on your Mac, if you use it there.
- Do not add paths of `api.github.com` to `rules.py` unless you need them. Each new path is something that the token can do.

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
| Credential | OAuth token of the Copilot CLI app, from the device code sign-in | OAuth token from your VS Code GitHub sign-in |
| Where the real token is | In the proxy only | In the dev container (VS Code gives it to the Chat extension) |

When you send a message in the Chat panel, this happens:

1. The Chat extension tries to exchange your OAuth token for a Copilot token
   (`GET api.github.com/copilot_internal/v2/token`). The proxy blocks this request.
2. The extension calls the model API. The proxy removes the token of VS Code and adds the token of the sandbox.
3. GitHub rejects the request, because the token of the sandbox is not the token that the Chat extension expects.

The proxy could let the VS Code token pass. We do not do this: the real token would be in the dev container,
and it can read and write all your repositories.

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
