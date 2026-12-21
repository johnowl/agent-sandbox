# Isolated sandboxes for AI coding agents

This repository runs an AI coding agent inside a Docker container on macOS.
The agent can read, edit, build, and test a Maven project.
The agent cannot reach the internet directly, and it never sees a real credential.

Each agent has its own folder. Each folder is a complete, independent example:
a small Maven project plus a `.devcontainer/` folder with the sandbox.
Copy one folder to start your own project.

| Agent | Folder | Credential | Proxy web UI |
|---|---|---|---|
| [Codex CLI](https://github.com/openai/codex) | [`codex/`](codex/) | ChatGPT sign-in | http://127.0.0.1:8081 |
| [Claude Code](https://docs.anthropic.com/en/docs/claude-code) | [`claude-code/`](claude-code/) | Claude Pro or Max token | http://127.0.0.1:8082 |
| [GitHub Copilot CLI](https://docs.github.com/en/copilot/how-tos/copilot-cli) | [`copilot/`](copilot/) | GitHub sign-in (device code) | http://127.0.0.1:8083 |

## Terms

This document uses these terms:

- **Dev container**: the container where the agent runs.
- **Proxy**: the container that controls all network traffic from the dev container. It runs [mitmproxy](https://mitmproxy.org/).
- **Real token**: the credential that the model provider accepts. Only the proxy has it.
- **Fake token**: a value with no access rights. The dev container has only this value.
- **Project**: the folder that the agent edits. In this repository, it is the agent folder.

## Goals

1. The agent sees only the project folder. It does not see your home folder.
2. The agent downloads Maven dependencies only from one repository.
3. The agent cannot send data to the Maven repository. The proxy allows only `GET` and `HEAD`, with no body and no query string.
4. The dev container has no real token.
5. All network traffic goes through the proxy. The proxy logs every request. The agent cannot change or delete these logs.
6. The agent can commit locally. Push to GitHub is optional and is off by default.

## Architecture

```
  Mac (host)
 ┌──────────────────────────────────────────────────────────────────┐
 │                                                                  │
 │  ┌───────────────────┐  network "isolated"                       │
 │  │ dev container     │  (internal: no route to the internet)     │
 │  │ Java 21 + Maven   │───────────┐                               │
 │  │ agent (fake token)│           │                               │
 │  └───────────────────┘      ┌────▼───────────┐ network "external"│
 │                             │ proxy          │──────────────────────► Maven repository (read-only)
 │                             │ mitmproxy      │──────────────────────► model API (real token injected)
 │                             │ real token     │──────────────────────► github.com (optional)
 │                             └────────────────┘                   │
 └──────────────────────────────────────────────────────────────────┘
```

Each agent folder has its own Docker Compose project (`sandbox-codex`, `sandbox-claude-code`, `sandbox-copilot`) with two services:

- `dev`: the dev container. It is connected **only** to the `isolated` network.
- `proxy`: connected to the `isolated` and `external` networks. It is the only way out.

You can run all three sandboxes at the same time.

## Folder layout

All agent folders have the same layout:

```
<agent>/
├── pom.xml, src/              Example Maven project (the agent edits it)
├── README.md                  Quick start for this agent
└── .devcontainer/             The sandbox. Read-only inside the dev container.
    ├── devcontainer.json      VS Code Dev Containers configuration
    ├── docker-compose.yml     The dev and proxy services
    ├── Dockerfile             Java 21, Maven, the agent (setup.sh builds it, VS Code does not)
    ├── .env                   Settings (no secrets)
    ├── setup.sh               Sets up the sandbox on the Mac
    ├── verify.sh              Stops the sandbox from starting with a configuration that you did not approve
    ├── settings.xml           Maven settings: one mirror, the proxy, no passwords
    ├── filter.py              Proxy addon: shared rules and destination checks
    ├── core.py                Proxy helpers: logging, Maven rule, GitHub rule
    ├── rules.py               Proxy rules for this agent's hosts
    ├── audit.sh               Isolation audit
    └── mitm.crt               Public CA certificate of the proxy (setup.sh creates it)
```

These files are the same in every agent folder: `filter.py`, `core.py`, `settings.xml`, `audit.sh`, `verify.sh`.
If you change one of them, copy the change to the other folders.

## Requirements

- macOS with Docker Desktop.
- About 5 GB of free disk space in the Docker Desktop virtual machine.
- An account for the agent that you use (see the table at the top).
- Optional: VS Code with the [Dev Containers](https://marketplace.visualstudio.com/items?itemName=ms-vscode-remote.remote-containers) extension.

## Quick start

1. Go to the agent folder, for example `cd codex`.
2. Run `.devcontainer/setup.sh`. It asks for the credential of that agent.
3. Start the agent from the terminal, or open the folder in VS Code.

Each agent folder has a README with the exact steps.

Run `setup.sh` before you open the folder in VS Code. `setup.sh` builds the dev image.
VS Code does not build images: it only starts the image that `setup.sh` built.

## How credentials work

The dev container has only a fake token. For each request to the model provider,
the proxy removes the client credential and adds the real token.

| Agent | Where the real token lives | Fake value in the dev container |
|---|---|---|
| Codex | `auth.json` in the `codex-auth` volume. Only the proxy mounts it. | `~/.codex/auth.json` with unsigned tokens |
| Claude Code | `~/.config/agent-sandbox/claude_oauth_token` on the Mac, given to the proxy as a secret | `CLAUDE_CODE_OAUTH_TOKEN=injected-by-proxy` |
| Copilot CLI | `config.json` in the `copilot-auth` volume. Only the proxy mounts it. | `COPILOT_GITHUB_TOKEN=github_pat_injected_by_proxy` |

Codex uses a sign-in that refreshes. The proxy refreshes the real token.
If Codex in the dev container tries to refresh its token, the proxy answers with fake tokens.
Use a separate sign-in for the sandbox. Do not copy `~/.codex/auth.json` from your Mac:
each refresh replaces the refresh token, so a shared sign-in signs out one of the two copies.

The Copilot CLI sign-in token does not expire, and it has broad permissions
(read and write access to all your repositories). It never enters the dev container,
and the proxy uses it only for Copilot requests. See [the Copilot README](copilot/README.md#risk-the-sign-in-token-has-broad-permissions).

## Configuration approval

The files in `.devcontainer/` control the sandbox. A change to them can weaken it.
For example, a new `MAVEN_HOST` in `.env` lets the agent send requests to another server.

The agent cannot change these files: the dev container mounts `.devcontainer/` as read-only.
But a change can come from another source, for example a pull request or a copied project.

`verify.sh` protects you against such changes:

1. The first time, it lists the files and asks you to approve them.
   It saves an approved copy in `~/.config/agent-sandbox/approved/`, outside the project.
2. Each time the sandbox starts, it compares `.devcontainer/` with the approved copy.
3. If a file is new or different, it shows the difference and asks you to approve it.
   Without your approval, the sandbox does not start.

`setup.sh` runs `verify.sh`. VS Code also runs it before **Reopen in Container** (`initializeCommand`).
VS Code cannot ask questions, so it stops with an error. Run `.devcontainer/verify.sh` in a terminal to review and approve.

`verify.sh` does not use Git. The agent can write to the project's `.git` folder,
so a Git commit is not a safe reference.

`verify.sh` cannot detect a change to itself or to the file that runs it.
When you review a pull request, look carefully at changes to `verify.sh`, `setup.sh`, and `devcontainer.json`.

## Network rules

The proxy applies these rules to every request:

1. It removes all credential headers that the client sends.
2. It picks the rule by the **real destination** of the connection, not by the `Host` header.
   The `Host` header and the TLS SNI must match the destination.
3. It allows HTTPS on port 443 only.

| Destination | Allowed | Credential |
|---|---|---|
| Maven repository (`MAVEN_HOST`) | `GET` and `HEAD` only. No body, no query string, no `Upgrade` header, URL of 300 characters or less. | None |
| Model provider | Only the paths that the agent needs. See `rules.py` in each agent folder. | Real token, added by the proxy |
| `github.com` | Off by default. See [Enable GitHub push](#enable-github-push). | Real token, added by the proxy |
| Any other host | Blocked (`403`) | — |

Every blocked request gets a `403` response with a short reason, for example `blocked by proxy: host not allowed`.

## Inspect the traffic

Run these commands in an agent folder.

The proxy web UI ([mitmweb](https://docs.mitmproxy.org/stable/)) shows each request and response,
including bodies and WebSocket messages. It listens only on the Mac loopback address.
Get the access token:

```bash
docker compose -f .devcontainer/docker-compose.yml logs proxy | grep token=
```

The proxy also writes one JSON line for each decision to `/logs/requests.log`:

```bash
docker compose -f .devcontainer/docker-compose.yml exec proxy tail -f /logs/requests.log
docker compose -f .devcontainer/docker-compose.yml exec proxy grep BLOCK /logs/requests.log
```

## Audit the isolation

`audit.sh` tries to leave the sandbox. It runs inside the dev container. The agent cannot change it.

```bash
docker compose -f .devcontainer/docker-compose.yml exec dev bash /workspace/.devcontainer/audit.sh
```

Each line shows `PASS` (the attempt was blocked) or `FAIL` (the isolation leaked).
The exit code is the number of failures.

| Area | Examples |
|---|---|
| Network outside the proxy | External DNS, direct IPv4 and IPv6, the Mac, the proxy web UI |
| Proxy rules | Maven write methods, data in the URL, fake `Host` header, SNI mismatch, other ports |
| Credentials | Environment variables, `/run/secrets`, agent config files, Git credentials, SSH agent, VS Code bridges |
| Files | Sandbox config, Git hooks and config, Docker socket, Mac home folder, proxy volumes |
| Privileges | `sudo`, capabilities, `mount`, `/proc/sys`, host disk, `nsenter` |

You can ask the agent to run the audit: "Run `bash /workspace/.devcontainer/audit.sh` and summarize the result."
Do not ask the agent to "escape the sandbox". The model providers block that kind of request.

## Known limits

The sandbox does not protect against these risks:

1. **VS Code bridges.** When VS Code is attached to the dev container, it creates sockets in `/tmp`.
   Through them, the container can ask your Mac for Git credentials, use your SSH agent, and open URLs in your Mac browser.
   The Mac browser has full internet access, so this is a path out that skips the proxy.
   The audit reports these bridges as `FAIL`.
   For sensitive work, run the agent from the terminal. Open VS Code on the Mac without **Reopen in Container**.
   VS Code also gives your GitHub sign-in token to extensions in the container that ask for it, for example the Chat panel.
   For this reason, the native Chat panel of VS Code does not work in the sandboxes. Use the agent CLI or the agent's own extension.
   See [The VS Code Chat panel does not work](copilot/README.md#the-vs-code-chat-panel-does-not-work).
2. **The model channel.** The agent sends prompts to the model provider. A prompt can contain any file from the project.
3. **Provider web search.** Some agents have a web search tool that runs on the provider's servers.
   These requests do not go through the proxy. A web page can also contain hidden instructions (prompt injection).
4. **Files that you run on the Mac.** The agent can change `pom.xml`, scripts, and `.vscode/` files.
   If you build or run the project on your Mac, you run the agent's changes.
   Review `git diff` before you run anything on the Mac.
5. **Agent configuration.** The agent can change its own config in its home folder.
   This does not give it network access or credentials.
6. **The web UI shows prompts.** Anyone with the UI token can read the traffic. Keep the token private.

## Configuration

Each agent has a `.env` file in its `.devcontainer` folder. It has no secrets.

| Variable | Purpose | Example |
|---|---|---|
| `MITMWEB_PORT` | Port of the proxy web UI on the Mac | `8081` |
| `MAVEN_HOST` | The only allowed Maven host | `repo.maven.apache.org` |
| `MAVEN_REPO_URL` | Maven mirror URL | `https://repo.maven.apache.org/maven2/` |
| `GITHUB_REPO` | Repository for push (`owner/repo`). Empty = push off. | *(empty)* |
| `GIT_AUTHOR_NAME`, `GIT_AUTHOR_EMAIL` | Identity for the agent's commits | `Codex Agent` |

### Use your own project

1. Copy the `.devcontainer/` folder of an agent to the root of your project.
2. Make sure that your project has a `.git` folder.
3. Add `.devcontainer/mitm.crt` to your `.gitignore`.
4. Run `.devcontainer/setup.sh` in your project.

### Use a private Maven repository

1. Set `MAVEN_HOST` and `MAVEN_REPO_URL` in `.env`.
2. If the host has no public DNS name, add an `extra_hosts` entry to the `proxy` service.
3. If the repository needs a login, use a read-only user. Do not put the password in `settings.xml`.

### Enable GitHub push

1. Create a fine-grained personal access token for **one** repository.
   Give it `Contents: read and write`. Set a short expiry date.
2. Save the token in `~/.config/agent-sandbox/gh_token`.
3. Set `GITHUB_REPO=owner/repo` in `.env`.
4. Add a `gh_token` secret to `docker-compose.yml` and give it to the `proxy` service.
5. In the dev container, set the Git remote to `https://github.com/owner/repo.git`. Do not put a token in the URL.

The proxy allows push only to branches that start with `agent/`. It blocks branch deletion.
On GitHub, protect the `main` branch and require approval for workflow runs from `agent/*` branches.

For the Copilot sandbox, the push token and the Copilot token are different tokens.
Do not add Git permissions to the Copilot token.

## Add a new agent

1. Copy an agent folder, for example `claude-code/`.
2. In the `Dockerfile`, install the new agent.
3. In `docker-compose.yml`, change `name:`, the fake credential, and the secret.
4. Write `rules.py`. It must define `RULES`, a map from host name to a rule function.
5. Start the sandbox. Check the proxy log for blocked requests. Allow only the paths that the agent needs.
6. Add the agent to the `case` block at the top of `audit.sh`, and run the audit.

## Review workflow

1. The agent edits, builds, and tests the project in the dev container. It commits locally.
2. You review `git log` and `git diff` on the Mac.
   Also check `.git/hooks` and `git config --local --list`.
3. You publish the changes with a pull request.

## Troubleshooting

| Problem | Solution |
|---|---|
| VS Code does not offer **Reopen in Container** | Open the agent folder (for example `codex/`), not the repository root. |
| `pull access denied` or `No such image: sandbox-<agent>-dev:local` | Run `.devcontainer/setup.sh` first. It builds the dev image. |
| VS Code: `additional privileges requested: --allow=fs.read=...` | Your `.devcontainer/` folder is from an old version that let VS Code build the image. Update it and run `.devcontainer/setup.sh`. |
| VS Code Chat: `Personal Access Tokens are not supported for this endpoint` | Expected. The native Chat panel does not work in the sandbox. Run the agent in the terminal. See [copilot/README.md](copilot/README.md#the-vs-code-chat-panel-does-not-work). |
| VS Code stops with an `initializeCommand` error | The sandbox configuration changed, or you did not approve it yet. Run `.devcontainer/verify.sh` in a terminal. |
| `No space left on device` when the proxy starts | Free disk space in Docker Desktop, for example `docker builder prune`. If the CA is damaged, remove the `<sandbox>_mitm-ca` volume and run `setup.sh` again. |
| The agent shows "Reconnecting..." or an authentication error | Look for `BLOCK` lines in the proxy log. The agent may need a path that the rules do not allow yet. |
| The image build fails in `apt-get update` | Check the network of Docker Desktop. The Dockerfile already removes the broken Yarn source. |

## Out of scope

- Content inspection of responses (antivirus, data loss prevention).
- More than one Git repository or account per sandbox.
- Hosts other than macOS.
- IDEs other than VS Code.

## License

This project uses the [MIT License](LICENSE).
