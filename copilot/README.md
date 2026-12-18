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

Do not use the Copilot Chat extension of VS Code in the dev container.
It uses the GitHub sign-in of your Mac, and it needs hosts that the proxy blocks.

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
| `api.github.com` | `GET /copilot_internal/user`, `GET /user` |
| `api.githubcopilot.com` and the plan hosts (`api.individual.`, `api.business.`, `api.enterprise.`) | `POST /chat/completions`, `POST /responses`, `POST /v1/messages`, `GET /models` |
| `repo.maven.apache.org` | `GET` and `HEAD` only |

The Copilot rules are a first version. They come from tests with an invalid token.
With a real token, Copilot CLI may need more paths. Check the blocked requests, and add only the paths that it needs to `rules.py`.

The proxy blocks the update check (`api.github.com/repos/github/copilot-cli/releases`). Copilot CLI works without it.
