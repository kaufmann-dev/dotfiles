# Dotfiles

[Scope and Safety](#scope-and-safety) · [Install and Update](#install-and-update) · [Configuration](#configuration)
· [MCP Servers](#mcp-servers) · [Skills](#skills) · [Repository Guide][agents-md]

Personal [chezmoi](https://www.chezmoi.io/) dotfiles for configuring Codex, OpenCode, Antigravity CLI, and Claude Code on a workstation or hosted web terminal. Installs shared agent instructions, reusable skills under `~/.agents/skills/`, and unified MCP server configs.

## Scope and Safety

All supported agent tools are configured for unrestricted execution without confirmation prompts (`approval_policy = "never"`, `bypassPermissions`, `always-proceed`, and `*` allow rules). Do not use these settings on untrusted checkouts such as forks or pull-request branches.

- **Managed configs**: `~/.codex/`, `~/.config/opencode/`, `~/.gemini/config/`, `~/.gemini/antigravity-cli/`, `~/.claude/`, `~/.claude.json`, and `~/.agents/skills/` (symlinked to `~/.claude/skills`). No home-level `~/AGENTS.md` is installed.
- **Prerequisites**: [chezmoi](https://www.chezmoi.io/) (`brew install chezmoi`, `sh -c "$(curl -fsLS get.chezmoi.io)" -- -b ~/.local/bin`, or `winget install twpayne.chezmoi`).
- **Optional tools**: Node.js/`npx` for the `github` MCP server, [Astral UV](https://docs.astral.sh/uv/) and `mcp_massive` for `massive`, and `agent-browser` with Chromium for browser automation (`agent-browser --help` before first use).

## Install and Update

Initialize and apply from GitHub (or use `chezmoi init --source-path . --apply` from a local checkout):

```sh
chezmoi init --apply https://github.com/kaufmann-dev/dotfiles.git
```

| Task                 | Command           | Notes                                           |
| -------------------- | ----------------- | ----------------------------------------------- |
| Preview changes      | `chezmoi diff`    | Shows pending changes without modifying `$HOME` |
| List managed files   | `chezmoi managed` | Verifies deployed target paths                  |
| Update from upstream | `chezmoi update`  | Pulls and applies the latest repository state   |
| Remove managed files | `chezmoi destroy` | Rolls back chezmoi-managed targets              |

## Configuration

This public repository stores no tokens or credentials. Copy the example config to `~/.config/chezmoi/chezmoi.toml`, fill in any optional keys under `[data]`, and re-apply:

```sh
cp ~/.config/chezmoi/chezmoi.toml.example ~/.config/chezmoi/chezmoi.toml
$EDITOR ~/.config/chezmoi/chezmoi.toml
chezmoi apply
```

| Key                | Required | Effect                                                                                             |
| ------------------ | -------- | -------------------------------------------------------------------------------------------------- |
| `is_web_terminal`  | No       | Set `true` in the hosted web terminal to include rootless Podman instructions; defaults to `false` |
| `context7_api_key` | No       | Authenticates `context7` MCP requests; unauthenticated when omitted                                |
| `github_pat`       | No       | Enables the `github` MCP server with a fine-grained PAT; omitted when unset                        |
| `massive_api_key`  | No       | Enables the `massive` MCP server; omitted when unset                                               |

## MCP Servers

All four agent tools receive the same MCP server definitions, merged into existing configs so user-added servers and tool-written settings survive `chezmoi apply`:

| MCP        | Transport   | Purpose                                                  |
| ---------- | ----------- | -------------------------------------------------------- |
| `context7` | Remote HTTP | Current library and framework documentation              |
| `gh_grep`  | Remote HTTP | Real-world code examples from public GitHub repositories |
| `github`   | Local `npx` | GitHub API workflows when repository work is authorized  |
| `massive`  | Local stdio | Financial market data when `mcp_massive` is installed    |

For `massive`, install the server binary on `PATH`:

```sh
uv tool install "mcp_massive @ git+https://github.com/massive-com/mcp_massive@v0.10.0"
```

## Skills

Skills deploy to `~/.agents/skills/`. Skills marked `No` under Auto-invoke require explicit `$skill-name` invocation.

| Skill                  | Purpose                                                                                       | Auto-invoke |
| ---------------------- | --------------------------------------------------------------------------------------------- | ----------- |
| `agents-md`            | Create, fix, and distill repository or subtree agent instructions from codebase evidence      | Yes         |
| `autofixer`            | Run a bounded audit-fix-verify loop that stays inside the repository                          | No          |
| `compliance-links`     | Add centralized imprint and privacy links to appropriate public website surfaces              | No          |
| `coolify`              | Configure and diagnose Coolify/Railpack deployments                                           | Yes         |
| `datatable`            | Guide context-sensitive decisions for creating, changing, or reviewing data tables            | Yes         |
| `design-md`            | Create and fix spec-compliant visual design documents from the implemented design system      | Yes         |
| `design-system`        | Give an app my personal look, with one shared theme for any framework or component library    | Yes         |
| `double-check`         | Find and fix what an earlier agent missed in an already good project, without redesigning it  | No          |
| `favicon-theming`      | Make favicons and standalone SVG icons adapt to light and dark mode                           | Yes         |
| `harness-guides`       | Add project-scoped MCP servers and subagents across agent harnesses                           | No          |
| `humanizer`            | Rewrite English and German so it does not read as AI-written, preserving substance and voice  | No          |
| `idiolect`             | Compile personal writing samples into an evidence-based writing-voice skill                   | No          |
| `mcp-server`           | Build remote MCP servers with OAuth and connected apps, or with a pasted service token        | No          |
| `md-table-formatter`   | Format Markdown tables after any table is created or modified                                 | Yes         |
| `oidc-auth`            | Add OpenID Connect authentication, replacing any local authentication                         | No          |
| `readme-md`            | Create and fix short, scannable READMEs; move technical detail to AGENTS.md or cut it         | Yes         |
| `revisit`              | Rework a project built by a weaker model to the standard of the current one                   | No          |
| `scaffold-web`         | Create a new web app with my design system, OIDC auth, compliance links, Coolify, and docs    | No          |
| `skull-modeling`       | Turn head CTs into finished, printable skull models with `segctl` and `maskctl`               | Yes         |
| `synthetic-student`    | Simulate student quiz attempts as an HTML report with a play-along timer and key corrections  | No          |
| `ui-cleanup`           | Clean up duplicated and inconsistent frontend UI when explicitly requested                    | No          |
| `ui-design-principles` | Apply UI guardrails to any app, whatever its look, and preserve the design it has             | Yes         |
| `vps-access`           | Grant the agent temporary, auto-expiring SSH access to a VPS without exposing the private key | Yes         |
| `write-like-david`     | Draft or rewrite German text in David's documented writing voice                              | No          |

[agents-md]: AGENTS.md
